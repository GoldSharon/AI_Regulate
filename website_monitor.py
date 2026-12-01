import asyncio
import logging
import re
from html.parser import HTMLParser
from time import monotonic
from typing import Literal
from urllib.parse import urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree

import httpx
import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field


OFFICIAL={host:regulator for regulator,domain in [('RBI','rbi.org.in'),('SEBI','sebi.gov.in'),('IRDAI','irdai.gov.in')] for host in (domain,'www.'+domain)}
OFFICIAL['rbidocs.rbi.org.in']='RBI'
INTERVALS={'manual':None,'hourly':60,'daily':1440}


def official_url(value):
    value=value.strip()
    if re.search(r'[\x00-\x20\\\x7f]',value):raise ValueError('Enter a valid official HTTPS URL.')
    parts=urlsplit(value);host=parts.hostname
    if parts.scheme!='https' or host not in OFFICIAL or parts.netloc.lower() not in (host,host+':443'):
        raise ValueError('Use an HTTPS URL on an official RBI, SEBI or IRDAI website.')
    return urlunsplit(('https',host,parts.path or '/',parts.query,''))


class ListingLinks(HTMLParser):
    def __init__(self):
        super().__init__();self.links=[];self.href=None;self.text=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.href=dict(attrs).get('href');self.text=[]
    def handle_data(self,data):
        if self.href:self.text.append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.href:
            self.links.append((self.href,' '.join(self.text)));self.href=None


def publications(data,base):
    results={};regulator=OFFICIAL[urlsplit(base).hostname]
    def add(link,title):
        if not link or not title or not title.strip():return
        try:url=official_url(urljoin(base,link))
        except ValueError:return
        if OFFICIAL[urlsplit(url).hostname]==regulator:results[url]=' '.join(title.split())[:500]
    if re.search(br'<(?:[\w.-]+:)?(?:rss|feed|RDF)(?:\s|>)',data[:8192],re.I):
        if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():raise ValueError('Unsupported feed format.')
        try:root=ElementTree.fromstring(data)
        except ElementTree.ParseError:raise ValueError('The regulator returned an unreadable feed.') from None
        for item in root.iter():
            if item.tag.split('}')[-1] not in ('item','entry'):continue
            title=item.find('{*}title');links=item.findall('{*}link')
            link=next((node.get('href') or node.text for node in links if node.get('rel','alternate')=='alternate'),None)
            add(link,'' if title is None else ''.join(title.itertext()))
    else:
        parser=ListingLinks();parser.feed(data.decode('utf-8-sig',errors='replace'));parser.close()
        for link,title in parser.links:
            if re.search(r'\.pdf(?:[?#]|$)|notificationuser\.aspx\?|/document-detail\b|/legal/(?:circulars|regulations|master-circulars)/.+\.html',link,re.I):add(link,title)
    if not results:raise ValueError('No supported publications found. Use an official feed or publication listing, not a homepage or PDF.')
    if len(results)>2000:raise ValueError('Listing too large. Choose a more specific feed.')
    return results


def fetch_publications(url):
    target=official_url(url);regulator=OFFICIAL[urlsplit(target).hostname];started=monotonic()
    with httpx.Client(timeout=8,follow_redirects=False) as client:
        for _ in range(3):
            with client.stream('GET',target) as response:
                if response.is_redirect:
                    target=official_url(urljoin(target,response.headers.get('location','')))
                    if OFFICIAL[urlsplit(target).hostname]!=regulator:raise ValueError('The listing redirected to another regulator.')
                    continue
                response.raise_for_status();data=bytearray()
                for chunk in response.iter_bytes(65536):
                    data.extend(chunk)
                    if len(data)>2_000_000 or monotonic()-started>20:raise ValueError('Listing exceeded the size or time limit.')
                return publications(bytes(data),target)
    raise ValueError('Too many redirects from the regulator.')


def check_site(db,site):
    first=site['baseline_at'] is None;added=0
    try:entries=fetch_publications(site['url'])
    except (httpx.HTTPError,ValueError) as error:
        status='Check failed: '+(str(error) if isinstance(error,ValueError) else 'regulator connection or HTTP error.')
    else:
        for url,title in entries.items():
            added+=db.execute('INSERT INTO website_publications(site_id,url,title,is_new) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING',(site['id'],url,title,not first)).rowcount
        if first:db.execute('UPDATE regulator_websites SET baseline_at=now() WHERE id=%s',(site['id'],))
        status=f'Baseline established · {added} publications' if first else f'{added} new publications'
    db.execute('''WITH checked AS (UPDATE regulator_websites SET checked_at=clock_timestamp(),last_result=%s,
        next_check=clock_timestamp()+interval '1 minute'*%s::integer WHERE id=%s RETURNING id,checked_at,last_result)
        INSERT INTO website_checks SELECT id,checked_at,last_result FROM checked''',(status,INTERVALS[site['mode']],site['id']))
    return {'result':status}


def check_due(connect):
    with connect() as db:
        site=db.execute('SELECT * FROM regulator_websites WHERE next_check<=now() ORDER BY next_check LIMIT 1 FOR UPDATE SKIP LOCKED').fetchone()
        if site:check_site(db,site)
        return bool(site)


async def monitor(connect):
    while True:
        try:more=await asyncio.to_thread(check_due,connect)
        except psycopg.Error:logging.warning('Website monitor will retry database connection');more=False
        await asyncio.sleep(1 if more else 30)


class WebsiteSettings(BaseModel):
    mode:Literal['manual','hourly','daily']='manual'


class Website(WebsiteSettings):
    name:str=Field(min_length=1,max_length=120)
    url:str=Field(min_length=1,max_length=2000)


def install(app,connect,identity):
    def officer(user=Depends(identity)):
        if user!='officer':raise HTTPException(403,'Intake officer required.')
    router=APIRouter(prefix='/api/websites',dependencies=[Depends(officer)])

    @router.post('',status_code=201)
    def register(form:Website):
        try:url=official_url(form.url)
        except ValueError as error:raise HTTPException(422,str(error)) from None
        name=form.name.strip()
        if not name:raise HTTPException(422,'Enter a website name.')
        with connect() as db:
            site=db.execute('''INSERT INTO regulator_websites(name,url,regulator,mode,next_check)
                VALUES (%s,%s,%s,%s,CASE WHEN %s THEN now() END) ON CONFLICT(url) DO NOTHING RETURNING id''',(name,url,OFFICIAL[urlsplit(url).hostname],form.mode,form.mode!='manual')).fetchone()
            if not site:raise HTTPException(409,'This website is already registered.')
        return site

    @router.post('/{site_id}/settings')
    def settings(site_id:int,form:WebsiteSettings):
        with connect() as db:
            site=db.execute('''UPDATE regulator_websites SET next_check=CASE WHEN %s='manual' THEN NULL
                WHEN mode=%s THEN next_check WHEN checked_at IS NULL THEN now()
                ELSE greatest(now(),checked_at+interval '1 minute'*%s::integer) END,mode=%s
                WHERE id=%s RETURNING mode,next_check''',(form.mode,form.mode,INTERVALS[form.mode],form.mode,site_id)).fetchone()
            if not site:raise HTTPException(404,'Unknown website.')
            return site

    @router.get('/{site_id}/history')
    def history(site_id:int):
        with connect() as db:
            return db.execute('SELECT checked_at,result FROM website_checks WHERE site_id=%s ORDER BY checked_at DESC LIMIT 30',(site_id,)).fetchall()

    @router.post('/{site_id}/check')
    def check(site_id:int):
        with connect() as db:
            try:site=db.execute('SELECT * FROM regulator_websites WHERE id=%s FOR UPDATE NOWAIT',(site_id,)).fetchone()
            except psycopg.errors.LockNotAvailable:raise HTTPException(409,'A check is already running.') from None
            if not site:raise HTTPException(404,'Unknown website.')
            return check_site(db,site)

    @router.get('/{site_id}/publications')
    def list_publications(site_id:int):
        with connect() as db:
            return db.execute('SELECT title,url,is_new FROM website_publications WHERE site_id=%s ORDER BY is_new DESC,discovered_at DESC,title LIMIT 100',(site_id,)).fetchall()
    app.include_router(router)

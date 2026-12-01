import json
import os
import re
from contextlib import contextmanager
from time import monotonic
from urllib.parse import urlsplit

import httpx
from opentelemetry.trace import StatusCode
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


provider = TracerProvider(resource=Resource.create({'service.name':'compliance-desk'}))
endpoint=os.getenv('LANGWATCH_ENDPOINT','').rstrip('/')
export_enabled=bool(os.getenv('LANGWATCH_API_KEY') and endpoint)
if export_enabled:
    headers = {'Authorization':'Bearer '+os.environ['LANGWATCH_API_KEY'],'X-Auth-Token':os.environ['LANGWATCH_API_KEY']}
    if os.getenv('LANGWATCH_PROJECT_ID'):
        headers['X-Project-Id'] = os.environ['LANGWATCH_PROJECT_ID']
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint+'/api/otel/v1/traces',headers=headers,timeout=4)))
tracer = provider.get_tracer('compliance.agents')

capture_previews=os.getenv('LANGWATCH_DEMO_PREVIEWS','').lower()=='true'
secret_pattern=re.compile(r'(?i)\b(?:bearer\s+\S+|(?:api[_ -]?key|password|token|secret)\s*[:=]\s*["\']?[^\s,;"\']+|sk-[\w-]+|[a-z0-9_+/=-]{32,})\b|[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b[A-Z]{5}\d{4}[A-Z]\b|(?<!\w)\+?\d[\d ().-]{7,}\d(?!\w)')


def preview(text):
    if not capture_previews:return '[preview disabled]'
    cleaned=' '.join(secret_pattern.sub('[redacted]',text).split())
    return cleaned[:480]+('…' if len(cleaned)>480 else '')


def trace_io(span,*,inputs=None,outputs=None):
    for field,value in [('input',inputs),('output',outputs)]:
        if value is None:continue
        span.set_attribute('langwatch.'+field,json.dumps({'type':'json','value':value},ensure_ascii=False,separators=(',',':')))


def trace_retrieval(span,query,documents):
    """Expose retrieved chunks using LangWatch's canonical RAG context attribute."""
    contexts=[{'document_id':'approved-handbook','chunk_id':document['section'],'content':document['text']}
              for document in documents]
    span.set_attribute('langwatch.rag.contexts',json.dumps(contexts,ensure_ascii=False,separators=(',',':')))
    span.set_attribute('retrieval.query',preview(query))


def trace_error(span,error):
    trace_io(span,outputs={'status':'failed','error_type':type(error).__name__,'http_status':getattr(error,'status_code',None)})
    span.set_status(StatusCode.ERROR)


def verify_remote(identifier):
    if not export_enabled:return {'status':'not_configured'}
    try:
        response=httpx.get(f'{endpoint}/api/v1/traces/{identifier}',headers=headers,timeout=4,follow_redirects=False)
        if response.status_code==404:return {'status':'not_found'}
        if response.status_code in (401,403):return {'status':'access_denied'}
        response.raise_for_status();data=response.json()
        if isinstance(data,dict):
            for record in (data,data.get('trace')):
                if not isinstance(record,dict) or identifier not in (record.get('trace_id'),record.get('traceId'),record.get('id')):continue
                result={'status':'confirmed'}
                link=record.get('platformUrl');public=urlsplit(os.getenv('LANGWATCH_PUBLIC_ENDPOINT',''))
                if isinstance(link,str) and public.scheme in ('http','https'):
                    target=urlsplit(link)
                    if (target.scheme,target.netloc)==(public.scheme,public.netloc) and target.path.endswith('/traces/'+identifier):result['url']=link
                return result
    except (ValueError,httpx.HTTPError):pass
    return {'status':'unavailable'}


@contextmanager
def model_span(operation,model):
    with tracer.start_as_current_span('azure.'+operation,attributes={'langwatch.span.type':'llm','gen_ai.provider.name':'azure.ai.openai','gen_ai.operation.name':operation,'gen_ai.request.model':model},record_exception=False,set_status_on_exception=False) as span:
        try:yield span
        except Exception as error:
            trace_error(span,error);raise


class Run:
    def __init__(self, agent,inputs=None):
        self.agent = agent
        self.inputs = inputs
        self.steps = []

    def __enter__(self):
        self.scope = tracer.start_as_current_span(self.agent,attributes={'langwatch.span.type':'agent','gen_ai.agent.name':self.agent}, record_exception=False, set_status_on_exception=False)
        self.root = self.scope.__enter__()
        trace_io(self.root,inputs=self.inputs)
        self.id = format(self.root.get_span_context().trace_id,'032x')
        return self

    @contextmanager
    def stage(self, name, category='tool',inputs=None):
        start = monotonic()
        with tracer.start_as_current_span(name,attributes={'langwatch.span.type':category}, record_exception=False, set_status_on_exception=False) as span:
            status = 'ok'
            trace_io(span,inputs=inputs)
            try:
                yield span
            except Exception as error:
                status = 'failed'
                trace_error(span,error)
                raise
            finally:
                span.set_attribute('stage.status',status)
                self.steps.append({'stage':name,'type':category,'status':status,'milliseconds':round((monotonic()-start)*1000)})

    def receipt(self):
        return {'trace':self.id,'steps':self.steps,'export_requested':export_enabled}

    def __exit__(self, kind, value, traceback):
        self.root.set_attribute('run.status','failed' if kind else 'ok')
        if kind:trace_error(self.root,value)
        self.scope.__exit__(None,None,None)

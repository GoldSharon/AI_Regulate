from html import escape
from os import environ
from urllib.parse import urlencode


DEPARTMENTS=('RBI','SEBI','IRDAI')
REVIEWERS={department:department.lower()+'_officer' for department in DEPARTMENTS}


def review_account(department):
    return REVIEWERS[department] if department else 'officer'


def review_recipient(department):
    return department.lower()+'-approver@example.test' if department else 'officer@example.test'


def review_message(finding):
    department=finding['review_department'] or 'General compliance'
    url=environ['APP_URL'].rstrip('/')+'/?'
    params={'finding':finding['id'],'rev':finding['rev']}
    links={decision:url+urlencode({**params,'decision':decision}) for decision in ('approve','reject')}
    body=(f"{department} officer review · revision {finding['rev']}\n\nSource: {finding['citation']}\n"
          f"Quoted clause: {finding['quote']}\n\nInterpretation: {finding['summary']}\nProposed action: {finding['action'] or 'None'}\n"
          f"Severity: {finding['severity']}\nRegulatory timing: {finding['regulatory_deadline']}\n\n"
          'This finding is pending. Choose Approve or Reject below, sign in as the assigned officer, add your review comment, and confirm. Opening this message or a link does not record a decision. Plain-text replies are not processed.')
    buttons=' '.join(f'<a href="{escape(link,quote=True)}" style="display:inline-block;padding:10px 18px;margin-right:8px;background:{color};color:white;border-radius:5px;text-decoration:none;font-weight:bold">{label}</a>' for label,color,link in [('Approve','#185829',links['approve']),('Reject','#9b2525',links['reject'])])
    html='<html><body><h2>'+escape(department)+' review requested</h2><p>'+escape(body).replace('\n','<br>')+'</p><p>'+buttons+'</p></body></html>'
    return body+'\n\nApprove: '+links['approve']+'\nReject: '+links['reject'],html

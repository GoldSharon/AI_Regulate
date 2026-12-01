import argparse
import json
from pathlib import Path
from shutil import copyfile
from zipfile import ZIP_DEFLATED, ZipFile

from analysis_engine import compare_previous, convert_pdf, key, local_extract, verify


def export(folder, destination):
    documents = sorted(folder.glob('[0-9][0-9]-*.pdf'))
    if len(documents) != 3:
        raise ValueError('Expected exactly three mock circular PDFs.')
    destination.mkdir(parents=True, exist_ok=True)
    outputs = []
    baseline = []
    report = {'mode':'local rule-based triage; no Azure call or officer decision', 'documents':[]}
    for document in documents:
        raw = document.read_bytes()
        pages, markdown, chunks = convert_pdf(raw)
        transcript = destination / document.with_suffix('.md').name
        transcript.write_text(markdown, encoding='utf-8')
        copyfile(document, destination / document.name)
        outputs.extend([destination / document.name, transcript])
        prior = baseline if document.name.startswith('02-') else []
        findings = []
        for clause, draft in local_extract(chunks):
            checked, controls, checks = verify(clause, compare_previous(clause, draft, prior), prior)
            findings.append({'page':clause['page'], 'clause':clause['ref'], 'quote':checked.quote,
                             'previous_quote':checked.previous_quote or None, 'candidate_controls':[item['control'] for item in controls],
                             'coverage':checked.verdict, 'checks':checks})
        report['documents'].append({'pdf':document.name, 'pdf_sha256':key(raw), 'markdown':transcript.name,
                                    'markdown_sha256':key(transcript.read_bytes()), 'findings':findings})
        if document.name.startswith('01-'):
            baseline = pages
    report_file = destination / 'extraction-results.json'
    report_file.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    with ZipFile(destination / 'three-circulars.zip', 'w', ZIP_DEFLATED) as archive:
        for output in [*outputs, report_file]:
            archive.write(output, output.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Convert the mock circulars and extract review candidates, without changing app data.')
    parser.add_argument('folder', type=Path)
    parser.add_argument('destination', type=Path)
    arguments = parser.parse_args()
    export(arguments.folder, arguments.destination)

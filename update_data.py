import csv
import json

def update_data():
    # Read Conference Journal Papers
    with open('Conference Journal Papers.csv', 'r', encoding='utf-8-sig') as f:
        papers = list(csv.DictReader(f))

    # Read Presentations
    with open('Presentations.csv', 'r', encoding='utf-8-sig') as f:
        presentations = list(csv.DictReader(f))

    # Combine and assign IDs
    all_documents = []
    doc_id = 1
    for paper in papers:
        new_paper = {}
        for key, value in paper.items():
            if key is not None:
                new_paper[key.lower()] = value
        new_paper['id'] = doc_id
        new_paper['author'] = new_paper.pop('authors', '')
        if 'date' not in new_paper:
            new_paper['date'] = ''
        all_documents.append(new_paper)
        doc_id += 1

    for pres in presentations:
        new_pres = {}
        for key, value in pres.items():
            if key is not None:
                new_pres[key.lower()] = value
        new_pres['id'] = doc_id
        new_pres['author'] = new_pres.pop('presenter', '')
        new_pres['type'] = 'presentation'
        all_documents.append(new_pres)
        doc_id += 1

    # Write to data.json
    with open('data.json', 'w') as f:
        json.dump(all_documents, f, indent=4)

if __name__ == '__main__':
    update_data()
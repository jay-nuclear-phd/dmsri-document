import csv
import io
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, Response
from werkzeug.utils import secure_filename
import json
import os
from datetime import datetime

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'

DATA_FILE = 'data.json'

def read_data():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, 'r') as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def write_data(data):
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f, indent=4)

def get_split_items(data, key):
    items = set()
    for doc in data:
        if key in doc and doc[key]:
            for item in doc[key].split(','):
                item_stripped = item.strip()
                if item_stripped:
                    items.add(item_stripped)
    return sorted(list(items))

def get_unique_items(data, key):
    items = set()
    for doc in data:
        if key in doc and doc[key]:
            items.add(doc[key].strip())
    return sorted(list(items))

def get_filtered_documents(args):
    documents = read_data()
    query = args.get('query', '').lower()
    type_filter = args.get('type')
    year_filter = args.get('year')
    status_filter = args.get('status')
    venue_filter = args.get('venue', '').lower()
    author_filter = args.get('author', '').lower()

    sort_by = args.get('sort_by', 'title')
    sort_order = args.get('sort_order', 'asc')

    if query:
        documents = [doc for doc in documents if query in doc['title'].lower() or query in doc.get('keywords', '').lower()]

    if type_filter:
        documents = [doc for doc in documents if doc['type'] == type_filter]
    
    if year_filter:
        documents = [doc for doc in documents if doc.get('date', '').startswith(year_filter)]

    if status_filter:
        documents = [doc for doc in documents if doc.get('status') == status_filter]

    if venue_filter:
        documents = [doc for doc in documents if venue_filter in doc.get('venue', '').lower()]

    if author_filter:
        documents = [doc for doc in documents if any(author_filter in author.strip().lower() for author in doc.get('author', '').split(','))]

    # Sorting logic
    if sort_by:
        documents.sort(key=lambda x: x.get(sort_by, '').lower(), reverse=(sort_order == 'desc'))
    
    return documents

@app.route('/')
def index():
    documents = get_filtered_documents(request.args)
    
    venues = get_unique_items(read_data(), 'venue')
    statuses = get_unique_items(read_data(), 'status')
    authors = get_split_items(read_data(), 'author')

    return render_template('index.html', documents=documents, venues=venues, statuses=statuses, authors=authors, sort_by=request.args.get('sort_by', 'title'), sort_order=request.args.get('sort_order', 'asc'))

@app.route('/download_table')
def download_table():
    documents = get_filtered_documents(request.args)
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow(['Title', 'Venue', 'Author(s)/Presenter', 'Keyword(s)', 'Status', 'Year/Month', 'Type'])
    
    for doc in documents:
        writer.writerow([
            doc.get('title', ''),
            doc.get('venue', ''),
            doc.get('author', ''),
            doc.get('keywords', ''),
            doc.get('status', ''),
            doc.get('date', ''),
            doc.get('type', '')
        ])
    
    output.seek(0)
    
    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=documents.csv"}
    )



@app.route('/add', methods=['GET', 'POST'])
def add():
    documents = read_data()
    if request.method == 'POST':
        new_id = max([doc['id'] for doc in documents]) + 1 if documents else 1
        
        file = request.files.get('file')
        bibtex_file = request.files.get('bibtex')
        
        filename = secure_filename(file.filename) if file and file.filename else None
        bibtex_filename = secure_filename(bibtex_file.filename) if bibtex_file and bibtex_file.filename else None
        
        if filename:
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        if bibtex_filename:
            bibtex_file.save(os.path.join(app.config['UPLOAD_FOLDER'], bibtex_filename))

        new_doc = {
            'id': new_id,
            'title': request.form['title'],
            'venue': request.form['venue'],
            'author': request.form['author'],
            'keywords': request.form['keywords'],
            'status': request.form['status'],
            'date': request.form['date'],
            'type': request.form['type'],
            'filename': filename,
            'bibtex_filename': bibtex_filename
        }
        documents.append(new_doc)
        write_data(documents)
        return redirect(url_for('index'))
    
    authors = get_split_items(documents, 'author')
    venues = get_unique_items(documents, 'venue')
    keywords = get_split_items(documents, 'keywords')
    statuses = get_unique_items(documents, 'status')
    return render_template('add.html', authors=authors, venues=venues, keywords=keywords, statuses=statuses)

@app.route('/edit/<int:doc_id>', methods=['GET', 'POST'])
def edit(doc_id):
    documents = read_data()
    doc = next((doc for doc in documents if doc['id'] == doc_id), None)
    if doc is None:
        return "Document not found!", 404

    if request.method == 'POST':
        doc['title'] = request.form['title']
        doc['venue'] = request.form['venue']
        doc['author'] = request.form['author']
        doc['keywords'] = request.form['keywords']
        doc['status'] = request.form['status']
        doc['date'] = request.form['date'] or 'TBD'
        doc['type'] = request.form['type']

        file = request.files.get('file')
        if file and file.filename:
            if doc.get('filename'):
                try:
                    os.remove(os.path.join(app.config['UPLOAD_FOLDER'], doc['filename']))
                except OSError:
                    pass
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            doc['filename'] = filename

        bibtex_file = request.files.get('bibtex')
        if bibtex_file and bibtex_file.filename:
            if doc.get('bibtex_filename'):
                try:
                    os.remove(os.path.join(app.config['UPLOAD_FOLDER'], doc['bibtex_filename']))
                except OSError:
                    pass
            bibtex_filename = secure_filename(bibtex_file.filename)
            bibtex_file.save(os.path.join(app.config['UPLOAD_FOLDER'], bibtex_filename))
            doc['bibtex_filename'] = bibtex_filename

        write_data(documents)
        return redirect(url_for('index'))

    authors = get_split_items(documents, 'author')
    venues = get_unique_items(documents, 'venue')
    keywords = get_split_items(documents, 'keywords')
    statuses = get_unique_items(documents, 'status')
    return render_template('edit.html', doc=doc, authors=authors, venues=venues, keywords=keywords, statuses=statuses)

@app.route('/delete/<int:doc_id>')
def delete(doc_id):
    documents = read_data()
    doc_to_delete = next((doc for doc in documents if doc['id'] == doc_id), None)
    
    if doc_to_delete:
        if doc_to_delete.get('filename'):
            try:
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], doc_to_delete['filename']))
            except OSError:
                pass
        if doc_to_delete.get('bibtex_filename'):
            try:
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], doc_to_delete['bibtex_filename']))
            except OSError:
                pass

    documents = [doc for doc in documents if doc['id'] != doc_id]
    write_data(documents)
    return redirect(url_for('index'))

@app.route('/download/<path:filename>')
def download(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

@app.route('/download_bibtex/<path:filename>')
def download_bibtex(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

@app.route('/download_proceedings')
def download_proceedings():
    documents = read_data()
    proceedings = [doc for doc in documents if doc.get('type') == 'conference proceeding']
    
    # Sort by date in descending order
    proceedings.sort(key=lambda x: datetime.strptime(x.get('date', '0000/00'), '%Y/%m'), reverse=True)

    output = []
    for doc in proceedings:
        author = doc.get('author', '')
        title = f'"{doc.get('title', '')}"'
        venue = doc.get('venue', '')
        
        date_str = doc.get('date', '')
        formatted_date = ''
        if date_str:
            try:
                dt_object = datetime.strptime(date_str, '%Y/%m')
                formatted_date = dt_object.strftime('%b, %Y') # e.g., Mar, 2025
            except ValueError:
                formatted_date = date_str # Fallback if date format is unexpected

        output.append(f"{author}, {title}, {venue}, {formatted_date}")
    
    response_content = "\n".join(output)
    return Response(
        response_content,
        mimetype="text/plain",
        headers={"Content-disposition": "attachment; filename=proceedings.txt"}
    )

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')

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
    doc_type_filter = args.get('doc_type_filter', 'journal_conference') # Default to journal_conference
    year_filter = args.get('year')
    status_filter = args.get('status')
    venue_filter = args.get('venue', '').lower()
    author_filter = args.get('author', '').lower()

    sort_by = args.get('sort_by', 'title')
    sort_order = args.get('sort_order', 'asc')

    if query:
        documents = [doc for doc in documents if query in doc['title'].lower() or query in doc.get('keywords', '').lower()]

    if doc_type_filter:
        if doc_type_filter == 'journal_conference':
            documents = [doc for doc in documents if doc.get('type') in ['journal paper', 'conference proceeding']]
        elif doc_type_filter == 'presentation':
            documents = [doc for doc in documents if doc.get('type') in ['presentation', 'poster']]
    
    if year_filter:
        documents = [doc for doc in documents if doc.get('date', '').startswith(year_filter)]

    if status_filter:
        documents = [doc for doc in documents if doc.get('status') == status_filter]

    if venue_filter:
        documents = [doc for doc in documents if venue_filter in doc.get('venue', '').lower()]

    if author_filter:
        documents = [doc for doc in documents if any(author_filter in author.strip().lower() for author in doc.get('author', '').split(','))]

    type_filter = args.get('type')
    if type_filter:
        documents = [doc for doc in documents if doc.get('type') == type_filter]

    # Sorting logic
    if sort_by:
        documents.sort(key=lambda x: x.get(sort_by, '').lower(), reverse=(sort_order == 'desc'))
    
    return documents

def get_unique_years(data):
    years = set()
    for doc in data:
        if 'date' in doc and doc['date']:
            year = doc['date'].split('/')[0] # Extract year from YYYY/MM or YYYY
            if year.isdigit(): # Ensure it's a valid year
                years.add(year)
    return sorted(list(years), reverse=True)

@app.route('/')
def index():
    documents = get_filtered_documents(request.args)
    
    # Get the selected document type
    doc_type_filter = request.args.get('doc_type_filter', 'journal_conference')

    # Filter documents based on the selected doc_type_filter for dropdowns
    if doc_type_filter == 'journal_conference':
        dropdown_docs = [doc for doc in read_data() if doc.get('type') in ['journal paper', 'conference proceeding']]
    elif doc_type_filter == 'presentation':
        dropdown_docs = [doc for doc in read_data() if doc.get('type') in ['presentation', 'poster']]
    else:
        dropdown_docs = read_data()

    venues = get_unique_items(dropdown_docs, 'venue')
    statuses = get_unique_items(read_data(), 'status') # Statuses can be from all documents
    authors = get_split_items(dropdown_docs, 'author')
    years = get_unique_years(read_data()) # Get all unique years
    types = get_unique_items(dropdown_docs, 'type') # Get types based on selected doc_type_filter

    return render_template('index.html', documents=documents, venues=venues, statuses=statuses, authors=authors, years=years, types=types, sort_by=request.args.get('sort_by', 'title'), sort_order=request.args.get('sort_order', 'asc'), selected_doc_type=doc_type_filter)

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

def _format_documents_by_year(documents):
    # Sort by date in descending order
    def sort_key_date(doc):
        date_str = doc.get('date', '')
        try:
            return datetime.strptime(date_str, '%Y/%m')
        except ValueError:
            try:
                return datetime.strptime(date_str, '%Y')
            except ValueError:
                return datetime(datetime.min.year, 1, 1)

    documents.sort(key=sort_key_date, reverse=True)

    grouped_by_year = {}
    for doc in documents:
        year = doc.get('date', '').split('/')[0] # Extract year
        if year not in grouped_by_year:
            grouped_by_year[year] = []
        grouped_by_year[year].append(doc)

    output_lines = []
    # Sort years in descending order
    sorted_years = sorted(grouped_by_year.keys(), reverse=True)

    for year in sorted_years:
        output_lines.append(f"{year}") # Add year header
        for doc in grouped_by_year[year]:
            author = doc.get('author', '')
            title = f'"{doc.get("title", "")}"'
            venue = doc.get('venue', '')

            date_str = doc.get('date', '')
            formatted_date = ''
            if date_str:
                try:
                    dt_object = datetime.strptime(date_str, '%Y/%m')
                    formatted_date = dt_object.strftime('%b %Y') # e.g., Mar 2025 (no comma)
                except ValueError:
                    try:
                        dt_object = datetime.strptime(date_str, '%Y')
                        formatted_date = dt_object.strftime('%Y') # e.g., 2025
                    except ValueError:
                        formatted_date = date_str # Fallback

            output_lines.append(f"{author}, {title}, {venue}, {formatted_date}")
        output_lines.append("") # Add line break after each year group

    return "\n".join(output_lines)

@app.route('/download_proceedings')
def download_proceedings():
    documents = read_data()
    proceedings = [doc for doc in documents if doc.get('type') == 'conference proceeding']
    response_content = _format_documents_by_year(proceedings)
    return Response(
        response_content,
        mimetype="text/plain",
        headers={"Content-disposition": "attachment; filename=proceedings.txt"}
    )

@app.route('/download_papers')
def download_papers():
    documents = read_data()
    papers = [doc for doc in documents if doc.get('type') == 'journal paper']
    response_content = _format_documents_by_year(papers)
    return Response(
        response_content,
        mimetype="text/plain",
        headers={"Content-disposition": "attachment; filename=papers.txt"}
    )

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5050)


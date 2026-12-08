# BookFlix Project

BookFlix is a smart digital library management system built with FastAPI,
SQLite, and the project's MiniORM.

## Features

- Register, update, search, and manage library members.
- View member details and borrowing history.
- Maintain a book catalog with title, author, ISBN, category, and total/available copies.
- Search by title, author, or ISBN; filter by category; and sort by recently added.
- Issue books to members, set due dates, and record returns.
- Calculate uncapped overdue fines at ₹5 per day; view balances, record partial or full payments, and review payment history.
- Reserve unavailable books with a FIFO queue, in-app ready notifications, held copies, and reservation checkout.
- Recommend books from member interests and reading history, with trending and most-borrowed lists.
- View dashboard counts for books, members, active loans, overdue loans, and availability.

## Run locally

From the project directory:

```powershell
python -m pip install -r requirements.txt
python seed_books.py
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 in your browser. The sample-data command is safe to
run again; it adds missing sample titles without duplicating existing books.
The starter catalog includes classic literature and technical books covering
Python, Java, AI, machine learning, HTML, CSS, frontend, and backend development.
The database path is configured by `DATABASE_URL` in `.env`.

## Run the end-to-end checks

```powershell
python test_e2e.py
```

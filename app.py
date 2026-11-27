from flask import Flask, render_template, request, session, redirect, url_for
import os
import sqlite3
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "book-atelier-secret-key")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "atelier123")
DATABASE = os.environ.get("DATABASE", "database.db")
def init_db():
    connection = sqlite3.connect(DATABASE)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            price REAL NOT NULL
        )
    """)

    # Проверяем, существует ли столбец description
    columns = [
        column[1]
        for column in connection.execute(
            "PRAGMA table_info(books)"
        ).fetchall()
    ]

    if "description" not in columns:
        connection.execute("""
            ALTER TABLE books
            ADD COLUMN description TEXT NOT NULL DEFAULT ''
        """)

    books = [
        ("Harry Potter", "J.K. Rowling", "Fantasy", "A magical story about a young wizard.", 6500),
        ("The Hobbit", "J.R.R. Tolkien", "Fantasy", "An adventure in Middle-earth.", 5800),
        ("Pride and Prejudice", "Jane Austen", "Classic", "A novel about love and society.", 4500),
        ("Little Women", "Louisa May Alcott", "Classic", "The story of four sisters.", 5000),
        ("The Great Gatsby", "F. Scott Fitzgerald", "Classic", "A story about the American Dream.", 4200),
        ("The Chronicles of Narnia", "C.S. Lewis", "Fantasy", "A magical journey to Narnia.", 6000)
    ]

    count = connection.execute(
        "SELECT COUNT(*) FROM books"
    ).fetchone()[0]

    if count == 0:
        connection.executemany("""
            INSERT INTO books (title, author, category, description, price)
            VALUES (?, ?, ?, ?, ?)
        """, books)

    connection.commit()
    connection.close()
init_db()
def get_books(search="", category="", sort=""):
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    query = "SELECT * FROM books WHERE 1=1"
    params = []
    if search:
        query += " AND (title LIKE ? OR author LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if category:
        query += " AND category = ?"
        params.append(category)
    if sort == "price_asc":
        query += " ORDER BY price ASC"
    elif sort == "price_desc":
        query += " ORDER BY price DESC"
    else:
        query += " ORDER BY id ASC"
    books = connection.execute(query, params).fetchall()
    connection.close()
    return books
@app.route("/book/<int:book_id>")
def book_detail(book_id):
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    book = connection.execute(
        "SELECT * FROM books WHERE id = ?",
        (book_id,)
    ).fetchone()
    connection.close()
    if book is None:
        return "Книга не найдена", 404
    return render_template("detail.html", book=book)
@app.route("/order/<int:book_id>", methods=["GET", "POST"])
def create_order(book_id):
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    book = connection.execute(
        "SELECT * FROM books WHERE id = ?",
        (book_id,)
    ).fetchone()
    if book is None:
        connection.close()
        return "Книга не найдена", 404
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        quantity_text = request.form.get("quantity", "1")
        try:
            quantity = int(quantity_text)
        except ValueError:
            quantity = 0
        if not name or not phone or quantity < 1 or quantity > 10:
            connection.close()
            return "Проверьте данные заказа", 400
        total_price = book["price"] * quantity
        connection.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_title TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                total_price REAL NOT NULL
            )
        """)
        connection.execute("""
            INSERT INTO orders
            (book_title, customer_name, phone, quantity, total_price)
            VALUES (?, ?, ?, ?, ?)
        """, (book["title"], name, phone, quantity, total_price))
        connection.commit()
        connection.close()
        return render_template(
            "order_success.html",
            name=name,
            total_price=total_price
        )
    connection.close()
    return render_template("order.html", book=book)
@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        password = request.form.get("password", "")
        if password == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        return render_template(
            "admin.html",
            error="Неверный пароль",
            logged_in=False
        )
    if not session.get("admin"):
        return render_template(
            "admin.html",
            error="",
            logged_in=False
        )
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    # Создаём таблицу заказов, если её ещё нет
    connection.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_title TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            total_price REAL NOT NULL
        )
    """)
    orders = connection.execute(
        "SELECT * FROM orders ORDER BY id DESC"
    ).fetchall()
    connection.close()
    return render_template(
        "admin.html",
        orders=orders,
        logged_in=True,
        error=""
    )
@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin"))
@app.route("/admin/add", methods=["POST"])
def add_book():
    if not session.get("admin"):
        return "Доступ запрещён", 403
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()
    price_text = request.form.get("price", "")
    try:
        price = float(price_text)
    except ValueError:
        price = 0
    if not title or not author or not description:
        return "Заполните все поля", 400
    if category not in ["Fantasy", "Classic"] or price <= 0:
        return "Проверьте категорию и цену", 400
    connection = sqlite3.connect(DATABASE)
    connection.execute("""
        INSERT INTO books
        (title, author, category, description, price)
        VALUES (?, ?, ?, ?, ?)
    """, (title, author, category, description, price))
    connection.commit()
    connection.close()
    return redirect(url_for("admin"))
@app.route("/")
def home():
    search = request.args.get("search", "")
    category = request.args.get("category", "")
    sort = request.args.get("sort", "")
    books = get_books(search, category, sort)
    return render_template(
        "index.html",
        books=books,
        search=search,
        category=category,
        sort=sort
    )
if __name__ == "__main__":
    app.run(debug=True)
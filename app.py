from flask import Flask, render_template, request, redirect, session, url_for
import sqlite3
import os

app = Flask(__name__)
app.secret_key = "secret123"

DB = "database.db"

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


# ------------------------
# CREATE DATABASE
# ------------------------

def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        password TEXT,
        role TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        price REAL,
        quantity INTEGER,
        image TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS cart(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_id INTEGER,
        qty INTEGER
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        total REAL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS order_items(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        product_id INTEGER,
        qty INTEGER,
        price REAL
    )
    """)

    conn.commit()
    conn.close()


# ------------------------
# DEFAULT PRODUCTS
# ------------------------

def insert_products():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM products")

    if cur.fetchone() is None:

        cur.execute("INSERT INTO products(name,price,quantity,image) VALUES (?,?,?,?)",
                    ("Keyboard", 120, 10, "keyboard.jpg"))

        cur.execute("INSERT INTO products(name,price,quantity,image) VALUES (?,?,?,?)",
                    ("Mouse", 50, 20, "mouse.jpg"))

        cur.execute("INSERT INTO products(name,price,quantity,image) VALUES (?,?,?,?)",
                    ("Laptop", 3500, 5, "laptop.jpg"))

    conn.commit()
    conn.close()


# ------------------------
# HOME PAGE
# ------------------------

@app.route("/")
def index():

    conn = get_db()
    products = conn.execute("SELECT * FROM products").fetchall()

    return render_template("index.html", products=products)


# ------------------------
# REGISTER
# ------------------------

@app.route("/register", methods=["GET","POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        conn.execute("INSERT INTO users(username,password,role) VALUES (?,?,?)",
                     (username,password,"user"))
        conn.commit()

        return redirect("/login")

    return render_template("register.html")


# ------------------------
# LOGIN
# ------------------------

@app.route("/login", methods=["GET","POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()

        user = conn.execute("SELECT * FROM users WHERE username=? AND password=?",
                            (username,password)).fetchone()

        if user:

            session["user_id"] = user["id"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect("/admin")

            return redirect("/")

    return render_template("login.html")


# ------------------------
# LOGOUT
# ------------------------

@app.route("/logout")
def logout():

    session.clear()
    return redirect("/")

#admin edit product
@app.route("/admin/edit/<int:id>", methods=["GET","POST"])
def edit_product(id):

    conn = get_db()

    if request.method == "POST":

        name = request.form["name"]
        price = request.form["price"]
        qty = request.form["quantity"]

        conn.execute("""
        UPDATE products
        SET name=?, price=?, quantity=?
        WHERE id=?
        """,(name,price,qty,id))

        conn.commit()

        return redirect("/admin")

    product = conn.execute("""
    SELECT * FROM products WHERE id=?
    """,(id,)).fetchone()

    return render_template("admin/edit_product.html",product=product)
# admin delete product
@app.route("/admin/delete/<int:id>")
def delete_product(id):

    conn = get_db()

    conn.execute("DELETE FROM products WHERE id=?",(id,))

    conn.commit()

    return redirect("/admin")
# order history
@app.route("/orders")
def orders():

    user_id = session["user_id"]

    conn = get_db()

    orders = conn.execute("""
    SELECT * FROM orders
    WHERE user_id=?
    """,(user_id,)).fetchall()

    return render_template("orders.html",orders=orders)
# ------------------------
# SEARCH
# ------------------------

@app.route("/search")
def search():

    keyword = request.args.get("q")

    conn = get_db()

    products = conn.execute("""
    SELECT * FROM products
    WHERE name LIKE ?
    """,('%'+keyword+'%',)).fetchall()

    return render_template("index.html", products=products)
# ------------------------
# REMOVE TO CART
# ------------------------

@app.route("/remove_cart/<int:id>")
def remove_cart(id):

    conn = get_db()

    conn.execute("DELETE FROM cart WHERE id=?",(id,))

    conn.commit()

    return redirect("/cart")
# ------------------------
# ADD TO CART
# ------------------------

@app.route("/add_cart/<int:id>")
def add_cart(id):

    user_id = session["user_id"]
    conn = get_db()

    item = conn.execute("""
    SELECT * FROM cart
    WHERE user_id=? AND product_id=?
    """,(user_id,id)).fetchone()

    if item:

        conn.execute("""
        UPDATE cart
        SET qty = qty + 1
        WHERE id=?
        """,(item["id"],))

    else:

        conn.execute("""
        INSERT INTO cart(user_id,product_id,qty)
        VALUES (?,?,1)
        """,(user_id,id))

    conn.commit()

    return redirect("/cart")


# ------------------------
# VIEW CART
# ------------------------

@app.route("/cart")
def cart():

    user_id = session["user_id"]

    conn = get_db()

    items = conn.execute("""
    SELECT cart.id,products.name,products.price,cart.qty
    FROM cart
    JOIN products ON cart.product_id=products.id
    WHERE cart.user_id=?
    """,(user_id,)).fetchall()

    total = sum(i["price"] * i["qty"] for i in items)

    return render_template("cart.html",items=items,total=total)


# ------------------------
# CHECKOUT
# ------------------------

@app.route("/checkout")
def checkout():

    user_id = session["user_id"]

    conn = get_db()

    items = conn.execute("""
    SELECT cart.id,products.id as pid,products.name,products.price,cart.qty
    FROM cart
    JOIN products ON cart.product_id=products.id
    WHERE cart.user_id=?
    """,(user_id,)).fetchall()

    total = sum(i["price"] * i["qty"] for i in items)

    cur = conn.cursor()

    cur.execute("INSERT INTO orders(user_id,total) VALUES (?,?)",
                (user_id,total))

    order_id = cur.lastrowid

    for i in items:

        cur.execute("""
        INSERT INTO order_items(order_id,product_id,qty,price)
        VALUES (?,?,?,?)
        """,(order_id,i["pid"],i["qty"],i["price"]))

    conn.execute("DELETE FROM cart WHERE user_id=?",(user_id,))

    conn.commit()

    return redirect(url_for("invoice",id=order_id))


# ------------------------
# INVOICE
# ------------------------

@app.route("/invoice/<int:id>")
def invoice(id):

    conn = get_db()

    items = conn.execute("""
    SELECT products.name,order_items.qty,order_items.price
    FROM order_items
    JOIN products ON order_items.product_id=products.id
    WHERE order_items.order_id=?
    """,(id,)).fetchall()

    total = sum(i["price"] * i["qty"] for i in items)

    return render_template("invoice.html",items=items,total=total)


# ------------------------
# ADMIN DASHBOARD
# ------------------------

@app.route("/admin")
def admin():

    conn = get_db()
    products = conn.execute("SELECT * FROM products").fetchall()

    return render_template("admin/dashboard.html",products=products)


# ------------------------
# ADD PRODUCT
# ------------------------

@app.route("/admin/add_product", methods=["GET","POST"])
def add_product():

    if request.method == "POST":

        name = request.form["name"]
        price = request.form["price"]
        quantity = request.form["quantity"]

        image = request.files["image"]
        image.save("static/images/"+image.filename)

        conn = get_db()

        conn.execute("""
        INSERT INTO products(name,price,quantity,image)
        VALUES (?,?,?,?)
        """,(name,price,quantity,image.filename))

        conn.commit()

        return redirect("/admin")

    return render_template("admin/add_product.html")


# ------------------------

if __name__ == "__main__":

    init_db()
    insert_products()

    app.run(debug=True)
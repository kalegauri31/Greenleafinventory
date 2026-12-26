import os, io, csv, sqlite3
from datetime import datetime, date, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, Response
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("GREENLEAF_DB", os.path.join(BASE_DIR, "greenleaf.db"))
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          user_id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
          password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','cashier')));
        CREATE TABLE IF NOT EXISTS suppliers(
          supplier_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          phone TEXT, email TEXT);
        CREATE TABLE IF NOT EXISTS products(
          product_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          category TEXT NOT NULL, unit_price REAL NOT NULL CHECK(unit_price>=0),
          stock_qty INTEGER NOT NULL DEFAULT 0 CHECK(stock_qty>=0),
          reorder_level INTEGER NOT NULL DEFAULT 5 CHECK(reorder_level>=0),
          expiry_date TEXT, supplier_id INTEGER,
          FOREIGN KEY(supplier_id) REFERENCES suppliers(supplier_id));
        CREATE TABLE IF NOT EXISTS sales(
          sale_id INTEGER PRIMARY KEY AUTOINCREMENT, sale_date TEXT NOT NULL,
          sale_time TEXT NOT NULL, user_id INTEGER NOT NULL, total_amount REAL NOT NULL,
          discount REAL NOT NULL DEFAULT 0,
          FOREIGN KEY(user_id) REFERENCES users(user_id));
        CREATE TABLE IF NOT EXISTS sale_items(
          sale_item_id INTEGER PRIMARY KEY AUTOINCREMENT, sale_id INTEGER NOT NULL,
          product_id INTEGER NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
          price REAL NOT NULL CHECK(price>=0),
          FOREIGN KEY(sale_id) REFERENCES sales(sale_id),
          FOREIGN KEY(product_id) REFERENCES products(product_id));
        """)
        if not db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            db.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                       ("admin", generate_password_hash("admin123"), "admin"))
            db.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                       ("cashier", generate_password_hash("cashier123"), "cashier"))
        if not db.execute("SELECT 1 FROM products LIMIT 1").fetchone():
            names = [("Rice 1kg","Grains",65),("Wheat Flour 1kg","Grains",48),
                     ("Sugar 1kg","Grocery",45),("Milk 1L","Dairy",32),
                     ("Bread","Bakery",35),("Apples 1kg","Fruits",140),
                     ("Potatoes 1kg","Vegetables",30),("Tomatoes 1kg","Vegetables",40),
                     ("Cooking Oil 1L","Grocery",145),("Tea 250g","Beverages",95)]
            for n,c,p in names:
                db.execute("INSERT INTO products(name,category,unit_price,stock_qty,reorder_level,expiry_date) VALUES(?,?,?,?,?,?)",
                           (n,c,p,40,8,(date.today()+timedelta(days=90)).isoformat()))

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/", methods=["GET"])
def index():
    return redirect(url_for("dashboard") if session.get("user_id") else url_for("login"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username=request.form.get("username","").strip()
        password=request.form.get("password","")
        with get_db() as db:
            user=db.execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.update(user_id=user["user_id"], username=user["username"], role=user["role"])
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    with get_db() as db:
        revenue=db.execute("SELECT COALESCE(SUM(total_amount),0) v FROM sales").fetchone()["v"]
        bills=db.execute("SELECT COUNT(*) v FROM sales").fetchone()["v"]
        products=db.execute("SELECT COUNT(*) v FROM products").fetchone()["v"]
        low=db.execute("SELECT COUNT(*) v FROM products WHERE stock_qty<=reorder_level").fetchone()["v"]
        recent=db.execute("""SELECT s.sale_id,s.sale_date,s.total_amount,u.username
                             FROM sales s JOIN users u ON u.user_id=s.user_id
                             ORDER BY s.sale_id DESC LIMIT 7""").fetchall()
    return render_template("dashboard.html", revenue=revenue,bills=bills,products=products,low=low,recent=recent)

@app.route("/products")
@login_required
def products():
    q=request.args.get("q","").strip()
    with get_db() as db:
        rows=db.execute("""SELECT p.*,s.name supplier_name FROM products p
          LEFT JOIN suppliers s ON p.supplier_id=s.supplier_id
          WHERE p.name LIKE ? OR p.category LIKE ? ORDER BY p.name""",(f"%{q}%",f"%{q}%")).fetchall()
    return render_template("products.html", products=rows, q=q)

@app.route("/products/add", methods=["GET","POST"])
@login_required
@admin_required
def product_add():
    if request.method=="POST":
        try:
            name=request.form["name"].strip(); category=request.form["category"].strip()
            price=float(request.form["unit_price"]); stock=int(request.form["stock_qty"])
            reorder=int(request.form["reorder_level"]); expiry=request.form.get("expiry_date") or None
            if not name or not category or price<0 or stock<0 or reorder<0: raise ValueError()
            with get_db() as db:
                db.execute("""INSERT INTO products(name,category,unit_price,stock_qty,reorder_level,expiry_date)
                              VALUES(?,?,?,?,?,?)""",(name,category,price,stock,reorder,expiry))
            flash("Product added.", "success"); return redirect(url_for("products"))
        except (ValueError,KeyError):
            flash("Enter valid product details. Price and stock cannot be negative.", "error")
    return render_template("product_form.html", product=None)

@app.route("/products/<int:pid>/edit", methods=["GET","POST"])
@login_required
@admin_required
def product_edit(pid):
    with get_db() as db: product=db.execute("SELECT * FROM products WHERE product_id=?",(pid,)).fetchone()
    if not product: flash("Product not found.","error"); return redirect(url_for("products"))
    if request.method=="POST":
        try:
            vals=(request.form["name"].strip(),request.form["category"].strip(),float(request.form["unit_price"]),
                  int(request.form["stock_qty"]),int(request.form["reorder_level"]),request.form.get("expiry_date") or None,pid)
            if not vals[0] or not vals[1] or vals[2]<0 or vals[3]<0 or vals[4]<0: raise ValueError()
            with get_db() as db:
                db.execute("""UPDATE products SET name=?,category=?,unit_price=?,stock_qty=?,reorder_level=?,expiry_date=? WHERE product_id=?""",vals)
            flash("Product updated.","success"); return redirect(url_for("products"))
        except (ValueError,KeyError):
            flash("Please enter valid values.","error")
    return render_template("product_form.html", product=product)

@app.route("/products/<int:pid>/delete", methods=["POST"])
@login_required
@admin_required
def product_delete(pid):
    with get_db() as db:
        used=db.execute("SELECT 1 FROM sale_items WHERE product_id=? LIMIT 1",(pid,)).fetchone()
        if used: flash("Cannot delete a product already included in a sale.","error")
        else: db.execute("DELETE FROM products WHERE product_id=?",(pid,)); flash("Product deleted.","success")
    return redirect(url_for("products"))

@app.route("/billing", methods=["GET","POST"])
@login_required
def billing():
    with get_db() as db: items=db.execute("SELECT * FROM products WHERE stock_qty>0 ORDER BY name").fetchall()
    if request.method=="POST":
        product_ids=request.form.getlist("product_id[]")
        quantities=request.form.getlist("quantity[]")
        discount=float(request.form.get("discount",0) or 0)
        if discount<0: flash("Discount cannot be negative.","error"); return redirect(url_for("billing"))
        try:
            cart=[]
            with get_db() as db:
                total=0
                for pid,qty in zip(product_ids,quantities):
                    pid=int(pid); qty=int(qty)
                    if qty<=0: raise ValueError("Quantity must be positive.")
                    p=db.execute("SELECT * FROM products WHERE product_id=?",(pid,)).fetchone()
                    if not p or p["stock_qty"]<qty: raise ValueError("Invalid product or insufficient stock.")
                    total += p["unit_price"]*qty; cart.append((p,qty))
                if not cart: raise ValueError("Add at least one item.")
                if discount>total: raise ValueError("Discount cannot exceed subtotal.")
                cur=db.execute("INSERT INTO sales(sale_date,sale_time,user_id,total_amount,discount) VALUES(?,?,?,?,?)",
                               (date.today().isoformat(),datetime.now().strftime("%H:%M:%S"),session["user_id"],round(total-discount,2),discount))
                sale_id=cur.lastrowid
                for p,qty in cart:
                    db.execute("INSERT INTO sale_items(sale_id,product_id,quantity,price) VALUES(?,?,?,?)",
                               (sale_id,p["product_id"],qty,p["unit_price"]))
                    db.execute("UPDATE products SET stock_qty=stock_qty-? WHERE product_id=?",(qty,p["product_id"]))
            return redirect(url_for("bill_detail", sale_id=sale_id))
        except (ValueError,TypeError) as e:
            flash(str(e) or "Please check the billing details.","error")
    return render_template("billing.html", products=items)

@app.route("/bill/<int:sale_id>")
@login_required
def bill_detail(sale_id):
    with get_db() as db:
        sale=db.execute("""SELECT s.*,u.username FROM sales s JOIN users u ON s.user_id=u.user_id WHERE sale_id=?""",(sale_id,)).fetchone()
        rows=db.execute("""SELECT p.name,si.quantity,si.price,si.quantity*si.price line_total
                           FROM sale_items si JOIN products p ON p.product_id=si.product_id WHERE si.sale_id=?""",(sale_id,)).fetchall()
    if not sale: return "Bill not found",404
    return render_template("bill.html",sale=sale,items=rows)

@app.route("/reports")
@login_required
@admin_required
def reports():
    start=request.args.get("start",(date.today()-timedelta(days=30)).isoformat())
    end=request.args.get("end",date.today().isoformat())
    with get_db() as db:
        sales=pd.read_sql_query("SELECT sale_id,sale_date,total_amount FROM sales WHERE sale_date BETWEEN ? AND ? ORDER BY sale_date",db,params=(start,end))
        top=pd.read_sql_query("""SELECT p.name,SUM(si.quantity) quantity,SUM(si.quantity*si.price) revenue
          FROM sale_items si JOIN products p ON p.product_id=si.product_id JOIN sales s ON s.sale_id=si.sale_id
          WHERE s.sale_date BETWEEN ? AND ? GROUP BY p.product_id ORDER BY quantity DESC LIMIT 10""",db,params=(start,end))
        categories=pd.read_sql_query("""SELECT p.category,SUM(si.quantity*si.price) revenue
          FROM sale_items si JOIN products p ON p.product_id=si.product_id JOIN sales s ON s.sale_id=si.sale_id
          WHERE s.sale_date BETWEEN ? AND ? GROUP BY p.category ORDER BY revenue DESC""",db,params=(start,end))
        slow=db.execute("""SELECT p.name,p.stock_qty,MAX(s.sale_date) last_sold
          FROM products p LEFT JOIN sale_items si ON p.product_id=si.product_id
          LEFT JOIN sales s ON si.sale_id=s.sale_id
          GROUP BY p.product_id HAVING last_sold IS NULL OR last_sold < date('now','-30 day')""").fetchall()
        low=db.execute("SELECT * FROM products WHERE stock_qty<=reorder_level ORDER BY stock_qty").fetchall()
        expiry=db.execute("SELECT * FROM products WHERE expiry_date IS NOT NULL AND expiry_date BETWEEN date('now') AND date('now','+15 day') ORDER BY expiry_date").fetchall()
    revenue=float(sales["total_amount"].sum()) if not sales.empty else 0
    avg=revenue/len(sales) if len(sales) else 0
    return render_template("reports.html",start=start,end=end,revenue=revenue,avg=avg,bills=len(sales),
                           top=top.to_dict("records"),categories=categories.to_dict("records"),
                           slow=slow,low=low,expiry=expiry)

@app.route("/reports/export")
@login_required
@admin_required
def export_reports():
    start=request.args.get("start","2000-01-01"); end=request.args.get("end",date.today().isoformat())
    with get_db() as db:
        rows=db.execute("SELECT sale_id,sale_date,sale_time,total_amount,discount FROM sales WHERE sale_date BETWEEN ? AND ? ORDER BY sale_date",(start,end)).fetchall()
    output=io.StringIO(); writer=csv.writer(output)
    writer.writerow(["Sale ID","Date","Time","Total Amount","Discount"])
    writer.writerows([tuple(r) for r in rows])
    return Response(output.getvalue(),mimetype="text/csv",headers={"Content-Disposition":"attachment; filename=sales_report.csv"})

@app.route("/products/import", methods=["POST"])
@login_required
@admin_required
def import_products():
    file=request.files.get("file")
    if not file or not file.filename.lower().endswith(".csv"):
        flash("Choose a CSV file.","error"); return redirect(url_for("products"))
    try:
        reader=csv.DictReader(io.StringIO(file.stream.read().decode("utf-8-sig")))
        with get_db() as db:
            for r in reader:
                db.execute("""INSERT INTO products(name,category,unit_price,stock_qty,reorder_level,expiry_date)
                              VALUES(?,?,?,?,?,?)""",
                           (r["name"],r["category"],float(r["unit_price"]),int(r["stock_qty"]),
                            int(r.get("reorder_level") or 5),r.get("expiry_date") or None))
        flash("Products imported.","success")
    except Exception:
        flash("CSV format is invalid. Required columns: name, category, unit_price, stock_qty. Optional: reorder_level, expiry_date.","error")
    return redirect(url_for("products"))

@app.route("/alerts")
@login_required
def alerts():
    with get_db() as db:
        low=db.execute("SELECT * FROM products WHERE stock_qty<=reorder_level").fetchall()
        expiry=db.execute("SELECT * FROM products WHERE expiry_date BETWEEN date('now') AND date('now','+15 day')").fetchall()
    return render_template("alerts.html",low=low,expiry=expiry)

@app.route("/chart.png")
@login_required
@admin_required
def chart():
    with get_db() as db:
        df=pd.read_sql_query("SELECT sale_date,SUM(total_amount) revenue FROM sales GROUP BY sale_date ORDER BY sale_date",db)
    fig,ax=plt.subplots(figsize=(8,3))
    if not df.empty: ax.plot(df["sale_date"],df["revenue"],marker="o"); ax.tick_params(axis="x",rotation=35)
    ax.set_title("Daily Revenue"); ax.set_ylabel("Revenue (₹)"); fig.tight_layout()
    buf=io.BytesIO(); fig.savefig(buf,format="png"); plt.close(fig); buf.seek(0)
    return send_file(buf,mimetype="image/png")

@app.route("/health")
def health(): return {"status":"ok"}

if __name__=="__main__":
    init_db()
    app.run(debug=True)

"""Generate 50+ products and 500+ sales over several months."""
import random, sqlite3
from datetime import date, timedelta, datetime
from werkzeug.security import generate_password_hash
from app import DB_PATH, init_db

random.seed(42)
init_db()
db=sqlite3.connect(DB_PATH); db.execute("PRAGMA foreign_keys=ON")
categories=["Fruits","Vegetables","Dairy","Bakery","Grains","Beverages","Grocery"]
adjectives=["Fresh","Organic","Premium","Daily","Classic","Green"]
items=["Rice","Apple","Banana","Potato","Tomato","Milk","Bread","Tea","Coffee","Sugar",
       "Flour","Oil","Onion","Carrot","Cheese","Yogurt","Juice","Lentils","Biscuits","Butter"]
for i in range(50):
    name=f"{random.choice(adjectives)} {random.choice(items)} {i+1}"
    db.execute("""INSERT OR IGNORE INTO products(name,category,unit_price,stock_qty,reorder_level,expiry_date)
      VALUES(?,?,?,?,?,?)""",(name,random.choice(categories),round(random.uniform(10,250),2),
      random.randint(20,100),random.randint(5,15),(date.today()+timedelta(days=random.randint(1,180))).isoformat()))
admin=db.execute("SELECT user_id FROM users WHERE username='admin'").fetchone()[0]
pids=[r[0] for r in db.execute("SELECT product_id FROM products")]
for _ in range(550):
    d=date.today()-timedelta(days=random.randint(0,150))
    cur=db.execute("INSERT INTO sales(sale_date,sale_time,user_id,total_amount,discount) VALUES(?,?,?,?,?)",
                   (d.isoformat(),f"{random.randint(8,21):02}:{random.randint(0,59):02}:00",admin,0,0))
    sid=cur.lastrowid; total=0
    for pid in random.sample(pids,k=random.randint(1,4)):
        qty=random.randint(1,4)
        row=db.execute("SELECT unit_price FROM products WHERE product_id=?",(pid,)).fetchone()
        price=row[0]; total+=price*qty
        db.execute("INSERT INTO sale_items(sale_id,product_id,quantity,price) VALUES(?,?,?,?)",(sid,pid,qty,price))
    db.execute("UPDATE sales SET total_amount=? WHERE sale_id=?",(round(total,2),sid))
db.commit(); db.close()
print("Seed data created: at least 50 products and 550 sales.")

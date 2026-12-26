import os, tempfile, pytest
from app import app, init_db

@pytest.fixture()
def client():
    fd,path=tempfile.mkstemp(); os.close(fd)
    old=app.config.get("TESTING")
    import app as app_module
    original=app_module.DB_PATH; app_module.DB_PATH=path
    app.config["TESTING"]=True
    init_db()
    with app.test_client() as c:
        yield c
    app_module.DB_PATH=original
    os.unlink(path)

def login(client, username="admin", password="admin123"):
    return client.post("/login",data={"username":username,"password":password},follow_redirects=True)

def test_login_success(client):
    assert b"Dashboard" in login(client).data

def test_login_failure(client):
    response=client.post("/login",data={"username":"admin","password":"wrong"})
    assert b"Invalid username" in response.data

def test_dashboard_requires_login(client):
    assert client.get("/dashboard").status_code==302

def test_admin_can_open_products(client):
    login(client); assert client.get("/products").status_code==200

def test_add_product(client):
    login(client)
    r=client.post("/products/add",data={"name":"Test Item","category":"Test","unit_price":"10","stock_qty":"20","reorder_level":"5"})
    assert r.status_code==302

def test_cashier_cannot_add_product(client):
    login(client,"cashier","cashier123")
    assert client.get("/products/add").status_code==302

def test_billing_reduces_stock(client):
    login(client)
    from app import get_db
    with get_db() as db: pid=db.execute("SELECT product_id FROM products LIMIT 1").fetchone()[0]
    client.post("/billing",data={"product_id[]":str(pid),"quantity[]":"2","discount":"0"})
    with get_db() as db: qty=db.execute("SELECT stock_qty FROM products WHERE product_id=?",(pid,)).fetchone()[0]
    assert qty==38

def test_negative_quantity_rejected(client):
    login(client)
    from app import get_db
    with get_db() as db: pid=db.execute("SELECT product_id FROM products LIMIT 1").fetchone()[0]
    r=client.post("/billing",data={"product_id[]":str(pid),"quantity[]":"-2","discount":"0"},follow_redirects=True)
    assert b"Quantity must be positive" in r.data

def test_alerts_page(client):
    login(client); assert client.get("/alerts").status_code==200

def test_health_endpoint(client):
    assert client.get("/health").json["status"]=="ok"

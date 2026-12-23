import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
import app as a
c = a.app.test_client()
r = c.post("/api/todos", json={"title": "Buy milk"}); assert r.status_code == 201; i = r.json["id"]
assert c.post("/api/todos", json={"title": "  "}).status_code == 400
assert c.get("/api/todos").json[0]["title"] == "Buy milk"
assert c.patch(f"/api/todos/{i}").status_code == 200 and c.get("/api/todos").json[0]["done"] == 1
assert c.patch("/api/todos/999").status_code == 404
x = c.post("/api/todos", json={"title": "x'); DROP TABLE todos;--"}); assert x.status_code == 201
assert len(c.get("/api/todos").json) == 2          # SQL injection attempt stored as plain text
assert c.delete(f"/api/todos/{i}").status_code == 204 and len(c.get("/api/todos").json) == 1
t = c.get("/api/trace").json; assert t and t[0]["sql"]
assert c.get("/").status_code == 200 and c.get("/health").data == b"ok"
print("ALL TESTS PASSED"); print(t[0])

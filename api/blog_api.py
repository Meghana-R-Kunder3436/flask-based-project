from flask import Blueprint, jsonify
import sqlite3

api = Blueprint("api", __name__)

@api.route("/api/posts")
def get_posts():
    conn = sqlite3.connect("blog.db")
    cur = conn.cursor()
    cur.execute("SELECT id, title, content FROM posts")
    data = cur.fetchall()
    conn.close()

    return jsonify(data)

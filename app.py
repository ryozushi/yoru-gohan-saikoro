"""
夜ごはんサイコロ 🍳🎲
「気分」と「かける時間」から、AI(Gemini) が今夜のメニューを3つ提案するWebアプリ。

- 画面（HTML）を返す      … "/"
- メニューを考えるAPI       … "/api/suggest"  (POSTで mood と minutes を受け取る)
- 動作確認用のおまけ        … "/api/health", "/api/models"

鍵(APIキー)はコードに書かない。環境変数 GEMINI_API_KEY から読む。
（Railway の「Variables」に GEMINI_API_KEY を入れて使う）
"""

import json
import os

import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# ---- 設定（環境変数で上書きできる） ---------------------------------------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
# モデル名は明示指定もできるが、未指定なら使えるFlash系を自動で選ぶ
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "").strip()
API_BASE = "https://generativelanguage.googleapis.com/v1beta"

# 自動で選んだモデルを覚えておく置き場（毎回探さないため）
_picked_model = {"name": None}


def pick_model():
    """使えるFlash系モデルを1つ選ぶ。GEMINI_MODELが指定されていればそれを使う。"""
    if GEMINI_MODEL:
        return GEMINI_MODEL
    if _picked_model["name"]:
        return _picked_model["name"]

    # 無料枠で実際に使えることが多いモデルを、この優先順で選ぶ。
    # （gemini-2.0系は無料枠0で弾かれることがあるため避ける）
    PREFERRED = (
        "gemini-flash-lite-latest",   # 軽い・速い・安い。今回の用途にベスト
        "gemini-2.5-flash-lite",
        "gemini-flash-latest",
        "gemini-2.5-flash",
    )

    # Geminiに「どのモデルが使える？」と聞いて、上の優先順で選ぶ
    try:
        resp = requests.get(f"{API_BASE}/models?key={GEMINI_API_KEY}", timeout=20)
        resp.raise_for_status()
        models = resp.json().get("models", [])
        usable = {
            m["name"].split("/")[-1]
            for m in models
            if "generateContent" in m.get("supportedGenerationMethods", [])
        }
        # まず優先リストから、使えるものを選ぶ
        for name in PREFERRED:
            if name in usable:
                _picked_model["name"] = name
                return name
        # 優先リストになければ、flash系で2.0以外・画像/音声系以外を選ぶ
        for name in sorted(usable):
            if "flash" in name and "2.0" not in name and not any(
                ng in name for ng in ("vision", "image", "tts", "audio")
            ):
                _picked_model["name"] = name
                return name
    except Exception as e:
        app.logger.warning("モデル自動選択に失敗: %s", e)

    # それでもダメなら無難な既定値
    _picked_model["name"] = "gemini-flash-lite-latest"
    return _picked_model["name"]


# AIへの指示文（プロンプト）。JSONで3つ返してもらう。
PROMPT_TEMPLATE = """あなたは日本の家庭料理にくわしい、やさしい料理アドバイザーです。
今夜の晩ごはんのメニューを「ちょうど3つ」提案してください。

# 条件
- 気分: {mood}
- かけられる時間: 約{minutes}分（買い物は含まず、調理だけの目安）

# ルール
- 日本の家庭で作りやすい、現実的なメニューにする
- {minutes}分でムリなく作れるものにする
- 3つはなるべくジャンルや主役の食材をバラけさせる
- むずかしい専門用語は使わない。親しみやすい言葉で。

# 出力形式（これ以外は何も書かない・マークダウンの```も付けない）
次のJSON配列だけを返す:
[
  {{"name": "料理名", "desc": "どんな料理か一言（30文字以内）", "time": "目安◯分", "tip": "作るときのコツや時短のヒントを一言"}},
  {{"name": "...", "desc": "...", "time": "...", "tip": "..."}},
  {{"name": "...", "desc": "...", "time": "...", "tip": "..."}}
]
"""


def ask_gemini(mood, minutes):
    """Geminiにメニューを3つ考えてもらい、Pythonのリストで返す。"""
    model = pick_model()
    url = f"{API_BASE}/models/{model}:generateContent?key={GEMINI_API_KEY}"
    prompt = PROMPT_TEMPLATE.format(mood=mood, minutes=minutes)

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 1.0,  # 毎回ちがう提案が出るように少し高め
            "responseMimeType": "application/json",
        },
    }

    resp = requests.post(url, json=payload, timeout=40)
    resp.raise_for_status()
    data = resp.json()

    # 返事の本文を取り出す
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    menus = json.loads(text)

    # 念のため整形（3つに揃える・欠けた項目を補う）
    cleaned = []
    for m in menus[:3]:
        cleaned.append(
            {
                "name": str(m.get("name", "おまかせの一品")).strip(),
                "desc": str(m.get("desc", "")).strip(),
                "time": str(m.get("time", f"目安{minutes}分")).strip(),
                "tip": str(m.get("tip", "")).strip(),
            }
        )
    return cleaned


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/suggest", methods=["POST"])
def suggest():
    if not GEMINI_API_KEY:
        return jsonify({"error": "サーバーに鍵(GEMINI_API_KEY)が設定されていません。"}), 500

    body = request.get_json(silent=True) or {}
    mood = str(body.get("mood", "")).strip() or "とくにこだわらない"
    minutes = str(body.get("minutes", "")).strip() or "30"

    try:
        menus = ask_gemini(mood, minutes)
        if not menus:
            return jsonify({"error": "メニューを思いつけませんでした。もう一度お試しを。"}), 502
        return jsonify({"menus": menus, "model": pick_model()})
    except requests.HTTPError as e:
        # Geminiからのエラー内容を分かりやすく返す（デプロイ時の調査用）
        detail = ""
        try:
            detail = e.response.json().get("error", {}).get("message", "")
        except Exception:
            detail = e.response.text[:300] if e.response is not None else ""
        app.logger.error("Gemini APIエラー: %s", detail)
        return jsonify({"error": f"AIの呼び出しに失敗しました: {detail}"}), 502
    except Exception as e:
        app.logger.exception("予期しないエラー")
        return jsonify({"error": f"うまくいきませんでした: {e}"}), 500


@app.route("/api/health")
def health():
    """動作確認用。鍵が入っているか・モデルは何かを返す。"""
    return jsonify(
        {
            "ok": True,
            "has_key": bool(GEMINI_API_KEY),
            "model": pick_model() if GEMINI_API_KEY else None,
        }
    )


@app.route("/api/diag")
def diag():
    """どのモデルが実際に使えるか（無料枠が通るか）を1つずつ試す調査口。"""
    if not GEMINI_API_KEY:
        return jsonify({"error": "鍵が設定されていません。"}), 500
    try:
        resp = requests.get(f"{API_BASE}/models?key={GEMINI_API_KEY}", timeout=20)
        resp.raise_for_status()
        usable = [
            m["name"].split("/")[-1]
            for m in resp.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
            and "flash" in m["name"]
            and "vision" not in m["name"]
        ]
    except Exception as e:
        return jsonify({"error": f"モデル一覧の取得に失敗: {e}"}), 502

    results = []
    for name in usable[:12]:
        url = f"{API_BASE}/models/{name}:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": "hi"}]}]}
        try:
            r = requests.post(url, json=payload, timeout=30)
            if r.status_code == 200:
                results.append({"model": name, "ok": True})
            else:
                msg = ""
                try:
                    msg = r.json().get("error", {}).get("message", "")[:120]
                except Exception:
                    msg = r.text[:120]
                results.append({"model": name, "ok": False, "status": r.status_code, "msg": msg})
        except Exception as e:
            results.append({"model": name, "ok": False, "msg": str(e)[:120]})

    working = [x["model"] for x in results if x.get("ok")]
    return jsonify({"working_models": working, "details": results})


@app.route("/api/models")
def models():
    """このキーで使えるモデル一覧（調査用のおまけ）。"""
    if not GEMINI_API_KEY:
        return jsonify({"error": "鍵が設定されていません。"}), 500
    try:
        resp = requests.get(f"{API_BASE}/models?key={GEMINI_API_KEY}", timeout=20)
        resp.raise_for_status()
        names = [
            m["name"].split("/")[-1]
            for m in resp.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
        return jsonify({"usable_models": names})
    except Exception as e:
        return jsonify({"error": str(e)}), 502


if __name__ == "__main__":
    # ローカル確認用。本番(Railway)では gunicorn が起動する。
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port, debug=True)

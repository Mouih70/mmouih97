#!/usr/bin/env python3
"""Publish the channel's Shorts with the YouTube Data API (runs in GitHub Actions, .github/workflows/youtube.yml).

The agent pushes youtube/<slug>/publish.json next to short.mp4 and meta.json:
    {"publish_at": "2026-12-30T10:00:00+00:00" | null, "nonce": 1}
This script uploads the video (public now, or scheduled by YouTube itself at publish_at) and writes
youtube/<slug>/publish_result.json: {"ok", "video_id", "url", "publish_at", "source_sha"} or {"ok": false, "error"}.
youtube/api-check/publish.json only checks the keys and the channel, without uploading.
youtube/channel-banner/publish.json sends youtube/channel-banner/banner.png as the channel banner (2560x1440, 6 MB).

Secrets (GitHub > Settings > Secrets and variables > Actions): YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
(scopes youtube.upload and youtube.readonly). They are never printed. Standard library only.
It refuses any other channel than CHANNEL_ID, and never uploads the same video twice.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(os.environ.get("YT_ROOT") or pathlib.Path(__file__).resolve().parents[2])
CHANNEL_ID = "UCj5O9b1oxd2C0RGOkE-FEsQ"
OAUTH = os.environ.get("YT_OAUTH_URL", "https://oauth2.googleapis.com/token")
API = os.environ.get("YT_API_URL", "https://www.googleapis.com")
PAUSE = float(os.environ.get("YT_PAUSE", "5"))
HINTS = {
    "invalid_grant": "refresh token refuse : refaire l'etape OAuth Playground (application « En production »)",
    "invalid_client": "YT_CLIENT_ID ou YT_CLIENT_SECRET incorrect",
    "unauthorized_client": "le refresh token vient d'un autre client OAuth : cocher « Use your own OAuth credentials »",
    "accessNotConfigured": "activer YouTube Data API v3 dans le projet Google Cloud",
    "SERVICE_DISABLED": "activer YouTube Data API v3 dans le projet Google Cloud",
    "youtubeSignupRequired": "ce compte Google n'a pas de chaine YouTube",
    "uploadLimitExceeded": "limite d'envois de la chaine atteinte pour aujourd'hui",
    "quotaExceeded": "quota de l'API atteint pour aujourd'hui",
    "insufficientPermissions": "autorisation manquante : cocher les deux acces YouTube",
    "ACCESS_TOKEN_SCOPE_INSUFFICIENT": "autorisation manquante : cocher les deux acces YouTube",
}


class Refused(Exception):
    pass


def call(method, url, headers=None, body=None, timeout=300):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()


def refused(step, status, body):
    text = body.decode("utf-8", "replace")
    if "invalid_client" in text:
        if "not found" in text:
            return Refused(f"{step}: YT_CLIENT_ID inconnu de Google (client supprime ou mal copie)")
        return Refused(f"{step}: YT_CLIENT_SECRET refuse (l'ID client existe ; code secret mal copie, "
                       "supprime, ou d'un autre client)")
    for key, hint in HINTS.items():
        if key in text:
            return Refused(f"{step}: {hint} ({key})")
    reason = ""
    try:
        err = json.loads(text).get("error")
        reason = err.get("message", "") if isinstance(err, dict) else str(err)
    except (ValueError, AttributeError):
        pass
    return Refused(f"{step}: HTTP {status} {reason[:200]}".strip())


def with_retry(step, fn):
    for attempt in range(4):
        try:
            status, headers, body = fn()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            status, headers, body = 0, {}, str(e).encode()
        if 200 <= status < 300:
            return headers, body
        if status not in (0, 429, 500, 502, 503, 504) or attempt == 3:
            raise refused(step, status, body)
        time.sleep(PAUSE * 2 ** attempt)


def access_token():
    names = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
    vals = {n: os.environ.get(n, "").strip() for n in names}
    missing = [n for n in names if not vals[n]]
    if missing:
        raise Refused("secrets GitHub manquants : " + ", ".join(missing))
    shape = []  # says which key is in the wrong box, never shows a value
    good = {names[0]: vals[names[0]].endswith(".apps.googleusercontent.com"),
            names[1]: vals[names[1]].startswith("GOCSPX-"), names[2]: vals[names[2]].startswith("1//")}
    if not vals[names[0]].endswith(".apps.googleusercontent.com"):
        shape.append("YT_CLIENT_ID ne finit pas par .apps.googleusercontent.com" +
                     (" (on dirait le code secret)" if vals[names[0]].startswith("GOCSPX-") else ""))
    if not vals[names[1]].startswith("GOCSPX-"):
        shape.append("YT_CLIENT_SECRET ne commence pas par GOCSPX-" +
                     (" (on dirait l'ID client)" if "googleusercontent" in vals[names[1]] else ""))
    if not vals[names[2]].startswith("1//"):
        shape.append("YT_REFRESH_TOKEN ne commence pas par 1//" +
                     (" (on dirait l'access token)" if vals[names[2]].startswith("ya29.") else ""))
    for n in names:
        if any(c.isspace() or c in "\"'" for c in vals[n]):
            shape.append(f"{n} contient un espace, un retour a la ligne ou un guillemet")
    marks = {names[0]: ".apps.googleusercontent.com", names[1]: "GOCSPX-", names[2]: "1//"}
    for n in names:
        if good[n]:
            continue
        v = vals[n]
        inside = [k for k in names if marks[k] in v]
        if n in inside:
            shape.append(f"{n} : la bonne cle est dedans, mais avec du texte en trop")
        elif inside:
            shape.append(f"{n} contient en fait {', '.join(inside)}")
        elif len(v) < 20:
            shape.append(f"{n} est trop court")
        elif v.startswith("http") or v.startswith("{"):
            shape.append(f"{n} contient une adresse ou un bloc JSON")
        elif len(v) > 300:
            shape.append(f"{n} est beaucoup trop long")
        elif set(v) & set("*\u2022\u25cf") or "\u2026" in v or "..." in v:
            shape.append(f"{n} contient une version masquee ou coupee (points ou etoiles)")
    if shape and len(set(vals.values())) < 3:
        shape.append("le meme texte a ete colle dans plusieurs secrets")
    if shape and good[names[0]] and good[names[1]]:  # Google says whether these two are right on their own
        body = urllib.parse.urlencode({"client_id": vals[names[0]], "client_secret": vals[names[1]],
                                       "refresh_token": "1//test", "grant_type": "refresh_token"}).encode()
        try:
            _, _, raw = call("POST", OAUTH, {"Content-Type": "application/x-www-form-urlencoded"}, body, 60)
            shape.append("ID client et code secret : " +
                         ("acceptes par Google" if b"invalid_grant" in raw else "REFUSES par Google"))
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
    if shape and not os.environ.get("YT_OAUTH_URL"):
        raise Refused("cle mal collee : " + " ; ".join(shape))
    body = urllib.parse.urlencode({"client_id": vals[names[0]], "client_secret": vals[names[1]],
                                   "refresh_token": vals[names[2]], "grant_type": "refresh_token"}).encode()
    _, raw = with_retry("connexion Google", lambda: call(
        "POST", OAUTH, {"Content-Type": "application/x-www-form-urlencoded"}, body, 60))
    return json.loads(raw)["access_token"]


def check_channel(token):
    _, raw = with_retry("lecture de la chaine", lambda: call(
        "GET", f"{API}/youtube/v3/channels?part=id,snippet&mine=true", {"Authorization": f"Bearer {token}"}, None, 60))
    ids = [c["id"] for c in json.loads(raw).get("items", [])]
    if CHANNEL_ID not in ids:
        raise Refused("mauvaise chaine : le token n'est pas celui de la chaine marketmall")


def metadata(meta, publish_at):
    status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True,
              "embeddable": True, "license": "youtube"}
    if publish_at:
        status.update(privacyStatus="private", publishAt=publish_at)  # YouTube makes it public at that time
    title, text = meta["title"].strip(), meta["description"].strip()
    if not title or len(title) > 100 or len(text.encode("utf-8")) > 5000 or any(c in title + text for c in "<>"):
        raise Refused("titre ou description refuses par YouTube (longueur, « < » ou « > »)")
    lang = meta.get("lang", "ar")  # language of the title and of the voice
    if lang not in ("ar", "en"):
        raise Refused("lang doit etre ar ou en")
    return {"snippet": {"title": title, "description": text, "tags": meta.get("tags", [])[:15],
                        "categoryId": str(meta.get("category_id", 26)), "defaultLanguage": lang,
                        "defaultAudioLanguage": lang}, "status": status}


def upload(path, body, token):
    """One resumable session: after a cut the same session goes on, so the video cannot be created twice."""
    size = path.stat().st_size
    head, _ = with_retry("ouverture de l'envoi", lambda: call(
        "POST", f"{API}/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"},
        json.dumps(body, ensure_ascii=False).encode("utf-8"), 60))
    session, data, offset, last = head.get("location"), path.read_bytes(), 0, ""
    if not session:
        raise Refused("YouTube n'a pas ouvert l'envoi")
    for attempt in range(6):
        try:
            h = {"Content-Type": "video/mp4"}
            if offset:
                h["Content-Range"] = f"bytes {offset}-{size - 1}/{size}"
            status, _, raw = call("PUT", session, h, data[offset:], 900)
            if status in (200, 201):
                return json.loads(raw)
            if status not in (429, 500, 502, 503, 504):
                raise refused("envoi", status, raw)
            last = f"HTTP {status}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = str(e)[:120]
        time.sleep(PAUSE * 2 ** attempt)
        try:
            status, h, raw = call("PUT", session, {"Content-Range": f"bytes */{size}"}, b"", 60)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = str(e)[:120]
            continue
        if status in (200, 201):
            return json.loads(raw)
        rng = h.get("range", "")
        offset = int(rng.rsplit("-", 1)[1]) + 1 if "-" in rng else 0
    raise Refused(f"envoi interrompu, resultat inconnu ({last}) : verifier la chaine avant tout nouvel essai")


def upload_banner(path, token):
    data = path.read_bytes()
    if len(data) > 6 * 1024 * 1024 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise Refused("banniere refusee : PNG de 6 Mo au plus")
    _, raw = with_retry("envoi de la banniere", lambda: call(
        "POST", f"{API}/upload/youtube/v3/channelBanners/insert?uploadType=media",
        {"Authorization": f"Bearer {token}", "Content-Type": "image/png"}, data, 300))
    return json.loads(raw).get("url")


def when(value):
    """publish_at as UTC, or None when it is empty or less than 10 minutes away (then: public now)."""
    if not value:
        return None
    t = dt.datetime.fromisoformat(value)
    if t.tzinfo is None:
        raise Refused("publish_at sans fuseau horaire")
    t = t.astimezone(dt.timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t > dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=10) else None


def results():
    for f in (ROOT / "youtube").glob("*/publish_result.json"):
        yield f, json.loads(f.read_text("utf-8"))


def main():
    todo = []
    for req in sorted((ROOT / "youtube").glob("*/publish.json")):
        sha = hashlib.sha256(req.read_bytes()).hexdigest()
        res = req.with_name("publish_result.json")
        old = json.loads(res.read_text("utf-8")) if res.exists() else {}
        if old.get("source_sha") != sha and not old.get("video_id"):
            todo.append((req, sha, res))
    if not todo:
        print("nothing to publish")
        return
    token, failure = None, None
    try:
        token = access_token()
        check_channel(token)
    except Refused as e:
        failure = str(e)
    done = {r.get("video_sha") for _, r in results() if r.get("video_id")}
    for req, sha, res in todo:
        out = {"ok": False, "source_sha": sha}
        try:
            if failure:
                raise Refused(failure)
            if req.parent.name == "api-check":
                out.update(ok=True, check="cles et chaine marketmall : ok")
            elif req.parent.name == "channel-banner":
                out.update(ok=True, banner_url=upload_banner(req.with_name("banner.png"), token))
            else:
                video = req.with_name("short.mp4")
                vsha = hashlib.sha256(video.read_bytes()).hexdigest()
                if vsha in done:
                    raise Refused("cette video est deja publiee")
                at = when(json.loads(req.read_text("utf-8")).get("publish_at"))
                got = upload(video, metadata(json.loads(req.with_name("meta.json").read_text("utf-8")), at), token)
                done.add(vsha)
                out.update(ok=True, video_id=got["id"], url=f"https://www.youtube.com/watch?v={got['id']}",
                           publish_at=at, video_sha=vsha)
        except Refused as e:
            out["error"] = str(e)
        except (KeyError, ValueError, OSError) as e:
            out["error"] = f"{type(e).__name__}: {str(e)[:150]}"
        res.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print(req.parent.name, "ok" if out["ok"] else out["error"])


if __name__ == "__main__":
    main()

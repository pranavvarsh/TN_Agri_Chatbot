"""Run beside the existing vector_db.py, graph_retrieval.py and neo4j_connection.py."""

import os, re, json, math, html, textwrap, importlib
from collections import Counter
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv

st.set_page_config(page_title="Paddy Schemes Advisor", page_icon="🌾", layout="wide")
load_dotenv(Path(__file__).with_name(".env"))
TITLE = "Tamil Nadu Paddy Agricultural Schemes Advisor"
PORTAL = "https://agritech.tnau.ac.in/expert_system/paddy/Schemes.html"
LANG = ["English", "தமிழ்", "Tanglish"]
import base64

image_path = Path(__file__).with_name("assets") / "paddy.webp"
background = (
    base64.b64encode(image_path.read_bytes()).decode() if image_path.exists() else ""
)
ss = st.session_state
ss.setdefault("answers", [])
st.markdown(
    """<style>
:root{--paddy:url(data:image/webp;base64,BACKGROUND)}
[data-testid="stAppViewContainer"],[data-testid="stApp"]{
background:linear-gradient(105deg,rgba(5,37,25,.57),rgba(15,45,18,.03) 85%),var(--paddy) center center / cover no-repeat fixed!important}
[data-testid="stHeader"]{background:transparent!important}
[data-testid="stToolbar"]{background:transparent}
[data-testid="stMainBlockContainer"],.main .block-container{padding:3.8rem clamp(1rem,4vw,5.8rem) 7rem!important;max-width:1460px}
.field-title{padding:clamp(18px,4vh,54px) 0 12px;color:white;text-shadow:0 2px 12px #10290f70}
.field-title>span{font-size:.78rem;letter-spacing:.2em;font-weight:700;color:#fff3bc;display:flex;align-items:center;gap:12px}
.field-title>span:before{content:'';display:block;width:32px;height:3px;background:#ffda76}
.field-title .headline{font-family:Georgia,serif!important;font-size:clamp(2rem,3.4vw,3.9rem)!important;font-weight:500!important;letter-spacing:-.035em;line-height:1.04!important;color:white!important;padding:12px 0!important}
.st-key-fieldpanel,.st-key-endedpanel{background:rgba(255,255,249,.965);border:1px solid #ffffffa6;border-radius:22px;box-shadow:0 12px 48px #102d1633;padding:clamp(16px,2vw,32px);color:#153f2c}
[data-testid="stSidebar"]{min-width:287px;background:#f6f8ef;color:#183e2a}
[data-testid="stSidebar"] [data-testid="stMetricValue"]{font-size:1.48rem;color:#176244}
[data-testid="stSidebar"] [data-testid="stMetricLabel"] p{font-size:.77rem}
[data-testid="stSidebar"] h3{color:#16462e}
[data-testid="stBaseButton-primary"]{background:#215b40!important;border-color:#215b40!important;color:white!important}
[data-testid="stButton"] button p{font-size:.88rem}
[data-testid="stBaseButton-secondary"],[data-testid="stDownloadButton"] button{background:#f8fbf4;color:#184630;border:1px solid #c4d6bf;border-radius:12px}
.st-key-fieldpanel [data-testid="stButton"] button{min-height:54px;height:auto!important;white-space:normal!important}.st-key-fieldpanel button p{white-space:normal!important;overflow:visible!important;display:block!important}
[data-testid="stBaseButton-secondary"]:hover{background:#e5f2dc;color:#12552b;border-color:#679977}
[data-testid="stChatMessage"]{border-radius:14px;padding:1rem;background:#f2f6ec;color:#193d29}
[data-testid="stBottom"],[data-testid="stBottom"]>div,[data-testid="stBottomBlockContainer"]{background:transparent!important}
[data-testid="stChatInput"]{border:1px solid #bfcdaf;border-radius:18px;box-shadow:0 6px 30px #172f2244;background:white;padding:4px}
[data-testid="stCaptionContainer"] p{color:#526559}
[data-testid="stExpander"] summary p{font-size:.88rem}
[data-testid="stSidebar"] [data-testid="stThumbValue"]{color:#216544}
@media(max-width:750px){.field-title{padding-top:12px}.field-title .headline{font-size:1.95rem!important}.field-title>span{font-size:.68rem}.st-key-fieldpanel{border-radius:16px}}
@media(prefers-color-scheme:dark){.st-key-fieldpanel,.st-key-endedpanel,[data-testid="stSidebar"],[data-testid="stChatMessage"]{background:#122d24f7;color:#f8faf3}
[data-testid="stSidebar"] h3,[data-testid="stCaptionContainer"] p,[data-testid="stSidebar"] [data-testid="stMetricValue"]{color:#c7e8ce}}
@media print{[data-testid="stSidebar"],[data-testid="stHeader"],[data-testid="stBottom"],button{display:none!important}}
[data-testid="stCaptionContainer"] p{opacity:1!important}
.field-title .headline {font-size:clamp(2rem,3.4vw,3.9rem)!important}
.field-title{color:white!important}
[data-testid="stRadio"] [data-baseweb="radio"]:has(input:checked) > div:first-child{background-color:#226348!important}
</style>""".replace("BACKGROUND", background),
    unsafe_allow_html=True,
)

if ss.get("ended"):
    with st.container(key="endedpanel"):
        st.title("🌾 Session ended")
        st.write("This chat has been cleared. Close this tab or start a new session.")
        if st.button("Start new session", type="primary"):
            ss.ended = False
            st.rerun()
    st.stop()


@st.cache_data(ttl=120, show_spinner=False)
def graph_snapshot():
    from neo4j_connection import get_driver

    with get_driver() as driver, driver.session() as session:
        return session.run("""
        MATCH (s:Scheme)-[r]->(v)
        WHERE r.fact_id IS NOT NULL
        RETURN elementId(s) AS sid, elementId(v) AS vid, s.name AS scheme,
        s.scope AS scope, r.category AS category, r.fact_id AS id,
        type(r) AS relationship, v.description AS content
        ORDER BY s.name, r.category, r.fact_id
        """).data()


from llm import ask


def plot(rows):
    quote = lambda s: json.dumps(textwrap.fill(s, 38), ensure_ascii=False)
    dot = [
        'digraph G { rankdir=LR; bgcolor="transparent"; node [shape=box style="rounded,filled" fontname="Helvetica" fontsize=11 fontcolor="#20342d" color="#b7ccc4"]; edge [color="#78968b" fontcolor="#798b85" fontsize=9];'
    ]
    for r in rows:
        a = quote(r["scheme"])
        b = quote(
            r["id"]
            + " · "
            + r["content"][:85]
            + ("…" if len(r["content"]) > 85 else "")
        )
        dot.extend(
            [
                f'{a} [fillcolor="#cdebd9"];',
                f'{b} [fillcolor="#fff0cc"];',
                f'{a} -> {b} [label={quote(r["relationship"])}];',
            ]
        )
    st.graphviz_chart("\n".join(dot + ["}"]))


def printable(t):
    esc = html.escape
    body = re.sub(r"(?m)^#+ +", "", t["answer"].replace("**", ""))
    out = f"""<!doctype html><html><head><meta charset="utf-8"><title>Paddy Advisor</title>
    <style>body{{font:16px/1.65 system-ui;max-width:780px;margin:32px auto;padding:0 22px;color:#20362f}}
    h1{{font-size:24px;border-bottom:3px solid #bd394b}}article{{white-space:pre-wrap}}section{{break-inside:avoid;border-top:1px solid #ccc;padding:12px 0}}button{{padding:10px 20px}}@media print{{button{{display:none}}}}</style></head><body>
    <button onclick="window.print()">Print / Save as PDF</button>
    <h1>{TITLE}</h1><h2>{esc(t["question"])}</h2><article>{esc(body)}</article>
    <p>{esc(t["mode"])} · {esc(t["lang"])} · Historical figures. Verify current terms.</p>
    <h2>Retrieved evidence</h2>"""
    for r in t["rows"]:
        out += f'<section><b>[{esc(r["id"])}] {esc(r["scheme"])}</b> · {esc(r["category"])}<br>{esc(r["content"])}<br><small>{esc(", ".join(r["scores"]))} · RRF {r["rrf"]:.6f}</small></section>'
    return out + f'<a href="{PORTAL}">TNAU Agritech Portal</a></body></html>'


def facts(rows):
    for r in rows:
        st.markdown(f"**[{r['id']}] {r['scheme']}** · {r['category']}")
        st.write(r["content"])
        if "scores" in r:
            st.caption(
                " · ".join(f"{key} {v:.4f}" for key, v in r["scores"].items())
                + f" · RRF {r['rrf']:.6f}"
            )
        elif "relationship" in r:
            st.caption(r["relationship"])


def display(t, i):
    with st.chat_message("user"):
        st.write(t["question"])
    with st.chat_message("assistant", avatar="🌾"):
        if not classic:
            st.caption("✓ Answer generated" if t["ok"] else "Evidence check")
        for notice in t["notices"]:
            st.warning(notice)
        st.markdown(t["answer"])
        if (
            t["ok"]
            and not classic
            and (t["detected"] != "English" or t["lang"] != "English")
        ):
            st.info(
                f"Cross-lingual retrieval · Detected {t['detected']} → Reply {t['lang']}\n\nEnglish search query · {t['query']}"
            )
        docs = [r for r in t["rows"] if set(r["scores"]) & {"ChromaDB", "BM25"}]
        links = [r for r in t["rows"] if "Neo4j" in r["scores"]]
        st.caption(
            f"{t['mode']} · {len(t['rows'])} unique facts · {len(docs)} document matches · {len(links)} graph matches"
        )
        if show:
            if docs:
                with st.expander(f"Retrieved document sources ({len(docs)})"):
                    facts(docs)
            if links:
                with st.expander(
                    f"Knowledge graph evidence & subgraph ({len(links)} facts)"
                ):
                    plot(links)
                    facts(links)
        st.download_button(
            "Download print view",
            printable(t).encode("utf8"),
            file_name=f"paddy-answer-{i+1}.html",
            mime="text/html",
            key=f"print{i}",
            help="Open the downloaded HTML and choose Print / Save as PDF. Includes all retrieved evidence.",
        )


try:
    import vector_db as db

    chunks = len(db.ids)
    vector_ok = db.ready()
except Exception as e:
    st.error(
        f"Could not load vector_db.py ({type(e).__name__}). Check schemes.md and dependencies. Run python scrape.py if the dataset is missing or empty."
    )
    st.stop()

try:
    snapshot = graph_snapshot()
except Exception:
    snapshot = None
nodes = len({r[key] for r in snapshot or [] for key in ("sid", "vid")})
with st.sidebar:
    st.subheader("Display & Session")
    classic = st.toggle(
        "Classical display mode",
        help="Hide extra prompts and translation notes for a simpler chat.",
    )
    st.divider()
    st.caption("Local Python backend · ChromaDB + Neo4j")
    if not vector_ok:
        st.warning("ChromaDB unavailable. Use BM25 or Neo4j.")
    if not snapshot:
        st.warning("Neo4j unavailable. Check Aura, then refresh.")
    elif vector_ok:
        st.success("ChromaDB and Neo4j connected")
    for col, label, val in zip(
        st.columns(3),
        ["Chunks", "KG nodes", "KG edges"],
        [
            chunks,
            nodes if snapshot is not None else "—",
            len(snapshot) if snapshot is not None else "—",
        ],
    ):
        col.metric(label, val)
    st.caption("Graph engine · Neo4j Aura")
    st.divider()
    custom = st.toggle(
        "Retrieval controls",
        True,
        help="Switch off to use the default hybrid settings.",
    )
    st.markdown("**Response language (மொழி)**")
    auto = st.toggle("Auto · match question", True)
    reply = None if auto else st.selectbox("Reply in", LANG)
    vec, lex, kg, k, w = vector_ok, True, bool(snapshot), 5, 0.55
    if custom:
        st.markdown("**Retrieval strategy**")
        vec = st.toggle("ChromaDB vector search", vector_ok, disabled=not vector_ok)
        lex = st.toggle("BM25 keyword search", True)
        kg = st.toggle("Neo4j knowledge graph", bool(snapshot), disabled=not snapshot)
        k = st.slider("Top-K combined facts", 1, 12, 5)
        if vec and lex:
            w = st.slider("Vector weight in document RRF", 0.05, 0.95, 0.55, 0.05)
            st.caption(f"ChromaDB {w:.2f} · BM25 {1-w:.2f}")
    show = st.toggle("Show evidence and scores", True)
    st.divider()
    st.markdown("**Maintenance**")
    c, d = st.columns(2)
    if c.button(
        "Rebuild index",
        help="Reload vector_db.py to rebuild the ChromaDB index from schemes.md. Neo4j is unchanged.",
    ):
        with st.spinner("Rebuilding ChromaDB…"):
            try:
                importlib.reload(db)
            except Exception:
                st.error("Cannot rebuild. Check schemes.md and restart.")
                st.stop()
            if not db.ready():
                st.error("Index rebuild failed.")
                st.stop()
            graph_snapshot.clear()
            ss.notice = "ChromaDB rebuilt. Neo4j data was left unchanged."
            st.rerun()
    if d.button("Clear chat"):
        ss.answers = []
    if st.button("Refresh graph status"):
        graph_snapshot.clear()
        st.rerun()
    st.caption(
        "Each question can use two OpenAI calls for language handling and the answer. Keep personal details out of questions."
    )

st.markdown(
    '<div class="field-title"><span>TAMIL NADU</span><div class="headline">Paddy Agricultural<br>Schemes Advisor</div></div>',
    unsafe_allow_html=True,
)
with st.container(key="fieldpanel"):
    left, right = st.columns([5, 1])
    page = left.radio(
        "Workspace",
        ["Chat Assistant", "Knowledge Graph Explorer"],
        horizontal=True,
        label_visibility="collapsed",
    )
    if right.button(
        "Exit app",
        type="primary",
        use_container_width=True,
        help="Clear this chat and end this browser session view. The local server stays running.",
    ):
        ss.answers = []
        ss.ended = True
        st.rerun()
    if "notice" in ss:
        st.success(ss.pop("notice"))
    st.caption(
        f"Historical information from the [TNAU Agritech Portal]({PORTAL}). Confirm current terms before applying."
    )
    if page == "Knowledge Graph Explorer":
        if not snapshot:
            st.info(
                "No scheme relationships available. Check Neo4j and refresh graph status."
            )
            st.stop()
        names = sorted(set(r["scheme"] for r in snapshot))
        scheme = st.selectbox(
            "Scheme",
            names,
            index=next((i for i, n in enumerate(names) if "NFSM" in n), 0),
        )
        subset = [r for r in snapshot if r["scheme"] == scheme]
        kinds = st.multiselect(
            "Relationships · leave empty for all",
            sorted(set(r["relationship"] for r in subset)),
        )
        selected = [r for r in subset if not kinds or r["relationship"] in kinds]
        st.caption(
            f"{len(selected)} relationships · {subset[0]['scope']} · select a relationship to narrow the diagram"
        )
        plot(selected)
        facts(selected)
        st.stop()

    mode = " + ".join(
        s for s, on in [("ChromaDB", vec), ("BM25", lex), ("Neo4j", kg)] if on
    )
    if not mode:
        st.warning("Enable a retrieval method to ask a question.")
    sample = None
    if not classic:
        st.write(
            "Select a sample or ask a question in **English**, **தமிழ்** or **Tanglish**."
        )
        examples = [
            "நெல் விதைப் பெருக்கத் திட்டத்தில் என்ன ஊக்கத்தொகை கிடைக்கும்?",
            "Paddy farm mechanization subsidy evlo kidaikkum? Yaarai contact pannanum?",
            "Who is eligible for the Seed Village Scheme?",
            "நெல் நடவு இயந்திரத்திற்கு NFSM திட்டத்தில் எவ்வளவு மானியம் கிடைக்கும்?",
        ]
        for j in (0, 2):
            for col, q in zip(st.columns(2), examples[j : j + 2]):
                if col.button(q, use_container_width=True, disabled=not mode):
                    sample = q

    for i, t in enumerate(ss.answers):
        display(t, i)
    st.caption(
        "Include the scheme name in each question. Earlier messages are displayed for reference."
    )
question = (
    st.chat_input(
        "Ask about paddy schemes, subsidies, eligibility or officers…",
        disabled=not mode,
        max_chars=800,
    )
    or sample
    or ""
).strip()
if question and mode:
    with st.chat_message("user"):
        st.write(question)
    with st.spinner("Retrieving evidence and checking citations…"):
        result = ask(question, reply, vec, lex, kg, k, w)
    ss.answers.append(result)
    st.rerun()

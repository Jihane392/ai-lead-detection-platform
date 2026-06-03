import streamlit as st
import pandas as pd
import sys, os, sqlite3

# ── PATH SETUP ────────────────────────────────────────────────────────────────
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# ── DB BOOTSTRAP  (crée les tables si elles n'existent pas) ──────────────────
DB_PATH = os.path.join(ROOT, "data", "leads.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def _init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT DEFAULT '',
        email TEXT DEFAULT '',
        telephone TEXT DEFAULT '',
        entreprise TEXT DEFAULT '',
        poste TEXT DEFAULT '',
        industrie TEXT DEFAULT '',
        site_web TEXT DEFAULT '',
        linkedin TEXT DEFAULT '',
        statut TEXT DEFAULT 'Nouveau',
        score INTEGER DEFAULT 0,
        source TEXT DEFAULT 'Manuel',
        notes TEXT DEFAULT '',
        date_creation TEXT DEFAULT CURRENT_TIMESTAMP,
        date_modification TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS activites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER,
        type_activite TEXT,
        description TEXT,
        date_activite TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (lead_id) REFERENCES leads(id)
    )""")
    conn.commit()
    # Données de démo si vide
    if cur.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 0:
        samples = [
            ("Martin","Sophie","s.martin@techcorp.fr","+33 6 12 34 56 78","TechCorp","Dir. Marketing","Technologie","techcorp.fr","","Qualifié",85,"LinkedIn",""),
            ("Dubois","Pierre","p.dubois@financeplus.fr","+33 6 98 76 54 32","FinancePlus","CEO","Finance","financeplus.fr","","En cours",70,"Scraping",""),
            ("Bernard","Marie","m.bernard@sante.fr","","SantéInnov","Responsable Innov.","Santé","","","Nouveau",40,"Formulaire",""),
            ("Leroy","Thomas","t.leroy@edulearn.fr","+33 7 11 22 33 44","EduLearn","Fondateur","Éducation","edulearn.fr","","Contacté",60,"Référence",""),
            ("Moreau","Claire","c.moreau@shopmax.fr","+33 6 55 44 33 22","ShopMax","Dir. Commerciale","Commerce","shopmax.fr","","Converti",95,"LinkedIn",""),
            ("Simon","Lucas","","","ImmoPLus","Agent Immo","Immobilier","","","Perdu",20,"Manuel",""),
            ("Laurent","Emma","e.laurent@marketpro.fr","+33 6 77 88 99 00","MarketPro","Chef de Projet","Marketing","marketpro.fr","","Nouveau",55,"Scraping",""),
        ]
        for s in samples:
            cur.execute("""INSERT INTO leads
                (nom,prenom,email,telephone,entreprise,poste,industrie,site_web,linkedin,statut,score,source,notes)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", s)
        conn.commit()
    conn.close()

_init_db()

# ── HELPERS ───────────────────────────────────────────────────────────────────
LEAD_STATUSES = ["Nouveau","Contacté","En cours","Qualifié","Converti","Perdu"]
INDUSTRIES    = ["Technologie","Finance","Santé","Éducation","Commerce","Immobilier","Marketing","Industrie","Transport","Autre"]

def db():
    c = sqlite3.connect(DB_PATH); c.row_factory = sqlite3.Row; return c

def get_leads(statut=None, industrie=None):
    q, p = "SELECT * FROM leads WHERE 1=1", []
    if statut:   q += " AND statut=?";   p.append(statut)
    if industrie: q += " AND industrie=?"; p.append(industrie)
    q += " ORDER BY date_creation DESC"
    conn = db(); df = pd.read_sql_query(q, conn, params=p); conn.close(); return df

def search_leads(query):
    conn = db()
    df = pd.read_sql_query("SELECT * FROM leads WHERE nom LIKE ? OR prenom LIKE ? OR email LIKE ? OR entreprise LIKE ? ORDER BY date_creation DESC",
                           conn, params=[f"%{query}%"]*4)
    conn.close(); return df

def add_lead(**kw):
    conn = db(); cur = conn.cursor()
    cur.execute("""INSERT INTO leads (nom,prenom,email,telephone,entreprise,poste,industrie,site_web,linkedin,statut,score,source,notes)
                   VALUES (:nom,:prenom,:email,:telephone,:entreprise,:poste,:industrie,:site_web,:linkedin,:statut,:score,:source,:notes)""", kw)
    conn.commit(); lid = cur.lastrowid
    cur.execute("INSERT INTO activites (lead_id,type_activite,description) VALUES (?,?,?)",
                (lid, "Création", f"Lead créé depuis {kw.get('source','Manuel')}"))
    conn.commit(); conn.close(); return lid

def update_lead(lead_id, **kw):
    conn = db(); cur = conn.cursor()
    kw['date_modification'] = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
    sets = ", ".join(f"{k}=?" for k in kw)
    cur.execute(f"UPDATE leads SET {sets} WHERE id=?", list(kw.values())+[lead_id])
    conn.commit(); conn.close()

def delete_lead(lead_id):
    conn = db(); cur = conn.cursor()
    cur.execute("DELETE FROM activites WHERE lead_id=?", (lead_id,))
    cur.execute("DELETE FROM leads WHERE id=?", (lead_id,))
    conn.commit(); conn.close()

def get_activites(lead_id):
    conn = db(); df = pd.read_sql_query("SELECT * FROM activites WHERE lead_id=? ORDER BY date_activite DESC", conn, params=[lead_id]); conn.close(); return df

def log_activite(lead_id, type_act, desc):
    conn = db(); conn.execute("INSERT INTO activites (lead_id,type_activite,description) VALUES (?,?,?)", (lead_id, type_act, desc)); conn.commit(); conn.close()

def get_stats():
    conn = db()
    total     = pd.read_sql_query("SELECT COUNT(*) c FROM leads", conn)['c'][0]
    par_stat  = pd.read_sql_query("SELECT statut, COUNT(*) count FROM leads GROUP BY statut", conn)
    par_ind   = pd.read_sql_query("SELECT industrie, COUNT(*) count FROM leads GROUP BY industrie ORDER BY count DESC", conn)
    par_src   = pd.read_sql_query("SELECT source, COUNT(*) count FROM leads GROUP BY source", conn)
    score_avg = pd.read_sql_query("SELECT AVG(score) avg FROM leads", conn)['avg'][0] or 0
    conn.close()
    return dict(total=total, par_statut=par_stat, par_industrie=par_ind, par_source=par_src, score_moyen=score_avg)

# ── PAGE CONFIG ───────────────────────────────────────────────────────────────
st.set_page_config(page_title="Lead Agent Pro", page_icon="🎯", layout="wide", initial_sidebar_state="expanded")

# ── STYLES ────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif;}
.stApp{background:linear-gradient(135deg,#0f0c29,#302b63,#24243e);color:#e0e0e0;}
section[data-testid="stSidebar"]{background:rgba(15,12,41,0.97);border-right:1px solid rgba(255,255,255,0.08);}
.metric-card{background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.12);border-radius:16px;padding:20px;text-align:center;backdrop-filter:blur(10px);transition:transform .2s;}
.metric-card:hover{transform:translateY(-3px);}
.metric-card .value{font-size:2.4rem;font-weight:700;color:#a78bfa;}
.metric-card .label{font-size:0.85rem;color:#9ca3af;margin-top:4px;}
.page-title{font-size:2rem;font-weight:700;background:linear-gradient(90deg,#a78bfa,#60a5fa);-webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:1rem;}
div[data-testid="stButton"]>button{background:linear-gradient(135deg,#7c3aed,#4f46e5);color:white;border:none;border-radius:8px;padding:8px 20px;font-weight:600;transition:all .2s;}
div[data-testid="stButton"]>button:hover{transform:translateY(-2px);box-shadow:0 4px 15px rgba(124,58,237,0.4);}
.stTextInput input,.stSelectbox select,.stTextArea textarea{background:rgba(255,255,255,0.07)!important;border:1px solid rgba(255,255,255,0.15)!important;border-radius:8px!important;color:#e0e0e0!important;}
hr{border-color:rgba(255,255,255,0.1);}
</style>
""", unsafe_allow_html=True)

# ── SIDEBAR ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🎯 Lead Agent Pro")
    st.markdown("---")
    page = st.radio("Nav", ["📊 Tableau de Bord","👥 Mes Leads","➕ Ajouter un Lead","🏛️ Appels d'Offres","🌐 Scraper Web","📧 Campagnes Email","⚙️ Paramètres"], label_visibility="collapsed")
    st.markdown("---")
    df_side = get_leads()
    st.markdown(f"**Total leads :** {len(df_side)}")
    conv_side = len(df_side[df_side['statut']=='Converti']) if len(df_side) else 0
    st.markdown(f"**Convertis :** {conv_side}")

# ══ DASHBOARD ═════════════════════════════════════════════════════════════════
if page == "📊 Tableau de Bord":
    import plotly.express as px
    st.markdown('<div class="page-title">📊 Tableau de Bord</div>', unsafe_allow_html=True)
    stats = get_stats(); df = get_leads()
    c1,c2,c3,c4 = st.columns(4)
    conv = len(df[df['statut']=='Converti']) if len(df) else 0
    rate = (conv/stats['total']*100) if stats['total'] else 0
    for col, val, lbl in [(c1,stats['total'],"Total Leads"),(c2,conv,"Convertis"),(c3,f"{stats['score_moyen']:.0f}","Score Moyen"),(c4,f"{rate:.1f}%","Taux Conversion")]:
        with col: st.markdown(f'<div class="metric-card"><div class="value">{val}</div><div class="label">{lbl}</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    col1,col2 = st.columns(2)
    with col1:
        st.subheader("📈 Leads par Statut")
        if not stats['par_statut'].empty:
            fig = px.pie(stats['par_statut'], values='count', names='statut',
                         color_discrete_sequence=['#60a5fa','#4ade80','#fbbf24','#c084fc','#34d399','#f87171'], hole=0.5)
            fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#e0e0e0', legend=dict(bgcolor='rgba(0,0,0,0)'))
            st.plotly_chart(fig, use_container_width=True)
    with col2:
        st.subheader("🏭 Leads par Industrie")
        if not stats['par_industrie'].empty:
            fig2 = px.bar(stats['par_industrie'], x='count', y='industrie', orientation='h', color='count', color_continuous_scale='Purples')
            fig2.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#e0e0e0', showlegend=False, coloraxis_showscale=False)
            st.plotly_chart(fig2, use_container_width=True)

    st.subheader("📋 Derniers Leads")
    if not df.empty:
        st.dataframe(df[['nom','prenom','entreprise','email','statut','score','source']].head(10), use_container_width=True, hide_index=True)

# ══ MES LEADS ═════════════════════════════════════════════════════════════════
elif page == "👥 Mes Leads":
    st.markdown('<div class="page-title">👥 Mes Leads</div>', unsafe_allow_html=True)
    cf1,cf2,cf3 = st.columns(3)
    with cf1: sq = st.text_input("🔍 Rechercher", placeholder="Nom, email, entreprise...")
    with cf2: fs = st.selectbox("Statut", ["Tous"]+LEAD_STATUSES)
    with cf3: fi = st.selectbox("Industrie", ["Tous"]+INDUSTRIES)

    df = search_leads(sq) if sq else get_leads(statut=fs if fs!="Tous" else None, industrie=fi if fi!="Tous" else None)
    st.markdown(f"**{len(df)} lead(s)**")

    BADGE = {"Nouveau":"#1e3a5f:#60a5fa","Contacté":"#1e3a2a:#4ade80","En cours":"#3a2e1e:#fbbf24",
             "Qualifié":"#2a1e3a:#c084fc","Converti":"#0f3a2a:#34d399","Perdu":"#3a1e1e:#f87171"}

    for _, row in df.iterrows():
        bg,fg = BADGE.get(row.get('statut','Nouveau'),"#333:#fff").split(":")
        with st.expander(f"🧑‍💼 {row.get('prenom','')} {row.get('nom','')} — {row.get('entreprise','')}  |  Score: {row.get('score',0)}/100"):
            a,b,c = st.columns(3)
            with a:
                st.markdown(f"**📧** {row.get('email','—')}")
                st.markdown(f"**📞** {row.get('telephone','—')}")
                st.markdown(f"**🏭** {row.get('industrie','—')}")
            with b:
                st.markdown(f"**💼** {row.get('poste','—')}")
                st.markdown(f"**🌐** {row.get('site_web','—')}")
                st.markdown(f"**📅** {str(row.get('date_creation',''))[:10]}")
            with c:
                st.markdown(f'<span style="background:{bg};color:{fg};padding:3px 10px;border-radius:20px;font-size:.8rem;font-weight:600">{row.get("statut","")}</span>', unsafe_allow_html=True)
                st.markdown(f"**🔗 Source:** {row.get('source','—')}")

            if row.get('notes'): st.caption(f"📝 {row['notes']}")

            ua,ub,uc = st.columns(3)
            with ua: ns = st.selectbox("Statut", LEAD_STATUSES, index=LEAD_STATUSES.index(row['statut']) if row['statut'] in LEAD_STATUSES else 0, key=f"s{row['id']}")
            with ub: nsc = st.slider("Score", 0, 100, int(row.get('score',0)), key=f"sc{row['id']}")
            with uc:
                st.write("")
                if st.button("💾 Sauvegarder", key=f"u{row['id']}"):
                    update_lead(row['id'], statut=ns, score=nsc)
                    log_activite(row['id'], "Mise à jour", f"Statut→{ns}, Score→{nsc}")
                    st.success("✅ Mis à jour !"); st.rerun()

            if st.button("🗑️ Supprimer", key=f"d{row['id']}"):
                delete_lead(row['id']); st.warning("Supprimé."); st.rerun()

            acts = get_activites(row['id'])
            if not acts.empty:
                st.markdown("**📜 Historique:**")
                for _, a in acts.iterrows():
                    st.caption(f"• {str(a.get('date_activite',''))[:16]} — {a.get('type_activite','')}: {a.get('description','')}")

# ══ AJOUTER UN LEAD ══════════════════════════════════════════════════════════
elif page == "➕ Ajouter un Lead":
    st.markdown('<div class="page-title">➕ Nouveau Lead</div>', unsafe_allow_html=True)
    with st.form("add_lead"):
        c1,c2 = st.columns(2)
        with c1:
            nom        = st.text_input("Nom *")
            prenom     = st.text_input("Prénom")
            email      = st.text_input("Email")
            telephone  = st.text_input("Téléphone")
            entreprise = st.text_input("Entreprise")
        with c2:
            poste      = st.text_input("Poste")
            industrie  = st.selectbox("Industrie", INDUSTRIES)
            site_web   = st.text_input("Site Web")
            linkedin   = st.text_input("LinkedIn")
            statut     = st.selectbox("Statut", LEAD_STATUSES)
            score      = st.slider("Score", 0, 100, 50)
            source     = st.text_input("Source", value="Manuel")
        notes = st.text_area("Notes", height=80)
        if st.form_submit_button("✅ Ajouter", use_container_width=True):
            if not nom: st.error("Le nom est obligatoire.")
            else:
                lid = add_lead(nom=nom, prenom=prenom, email=email, telephone=telephone,
                               entreprise=entreprise, poste=poste, industrie=industrie,
                               site_web=site_web, linkedin=linkedin, statut=statut,
                               score=score, source=source, notes=notes)
                st.success(f"✅ Lead **{prenom} {nom}** ajouté (ID: {lid})")

# ══ APPELS D'OFFRES ══════════════════════════════════════════════════════════
elif page == "🏛️ Appels d'Offres":
    st.markdown('<div class="page-title">🏛️ Appels d\'Offres (AO)</div>', unsafe_allow_html=True)

    # Import de l'agent de détection
    try:
        sys.path.insert(0, ROOT)
        from agents.detection_agent import fetch_ao_marchespublics, scrape_generic_ao, score_ao
        agent_ok = True
    except Exception as e:
        st.error(f"Erreur chargement agent détection : {e}"); agent_ok = False

    if agent_ok:
        tab1, tab2 = st.tabs(["🇲🇦 Portail Marocain (marchespublics.gov.ma)", "🌐 Autre URL"])

        # ── TAB 1 : marchespublics.gov.ma ──
        with tab1:
            st.markdown("Scrape directement le **Portail Marocain des Marchés Publics** et liste les consultations en cours.")
            cfa, cfb, cfc = st.columns(3)
            with cfa:
                cat = st.selectbox("Catégorie", ["","Travaux","Fournitures","Services"], format_func=lambda x: x or "Toutes")
            with cfb:
                kws = st.text_input("Mots-clés (scoring)", placeholder="informatique, réseau, sécurité...")
            with cfc:
                max_p = st.slider("Pages max", 1, 5, 2)

            if st.button("🔍 Rechercher les AO", use_container_width=True, key="btn_ao_ma"):
                with st.spinner("Connexion au portail et extraction des AO en cours..."):
                    ao_list, errors = fetch_ao_marchespublics(categorie=cat, mots_cles=kws, max_pages=max_p)

                if errors:
                    for err in errors:
                        st.warning(f"⚠️ {err}")

                if ao_list:
                    st.success(f"✅ **{len(ao_list)} opportunité(s)** détectée(s)")

                    # Calculer scores
                    for ao in ao_list:
                        ao['score_pertinence'] = score_ao(ao, kws)

                    # Trier par score
                    ao_list.sort(key=lambda x: x['score_pertinence'], reverse=True)

                    # Affichage tableau
                    import pandas as pd
                    df_ao = pd.DataFrame(ao_list)
                    cols_show = [c for c in ['score_pertinence','procedure','categorie','reference','titre','acheteur','date_limite','lieu'] if c in df_ao.columns]
                    st.dataframe(
                        df_ao[cols_show].rename(columns={
                            'score_pertinence':'⭐ Score','procedure':'Procédure',
                            'categorie':'Catégorie','reference':'Référence',
                            'titre':'Objet','acheteur':'Acheteur',
                            'date_limite':'Date Limite','lieu':'Lieu'
                        }),
                        use_container_width=True, hide_index=True
                    )

                    # Détails par AO
                    st.markdown("---")
                    st.subheader("📋 Détails des opportunités")
                    for i, ao in enumerate(ao_list[:20]):
                        score_color = "#34d399" if ao['score_pertinence']>=70 else "#fbbf24" if ao['score_pertinence']>=40 else "#f87171"
                        with st.expander(f"{'🔥' if ao['score_pertinence']>=70 else '📄'} [{ao.get('reference','—')}] {ao.get('titre','Sans titre')[:90]}"):
                            c1,c2,c3 = st.columns(3)
                            with c1:
                                st.markdown(f"**🏢 Acheteur :** {ao.get('acheteur','—')}")
                                st.markdown(f"**📋 Procédure :** {ao.get('procedure','—')}")
                                st.markdown(f"**🏷️ Catégorie :** {ao.get('categorie','—')}")
                            with c2:
                                st.markdown(f"**📅 Publié le :** {ao.get('date_pub','—')}")
                                st.markdown(f"**⏰ Date limite :** {ao.get('date_limite','—')}")
                                st.markdown(f"**📍 Lieu :** {ao.get('lieu','—')}")
                            with c3:
                                st.markdown(f'<b>⭐ Score pertinence :</b> <span style="color:{score_color};font-weight:700;font-size:1.3rem">{ao["score_pertinence"]}/100</span>', unsafe_allow_html=True)
                                if ao.get('lien_detail'):
                                    st.markdown(f"[🔗 Voir le détail complet]({ao['lien_detail']})")

                            # Importer comme lead
                            if st.button("💾 Importer comme Lead", key=f"ao_imp_{i}"):
                                add_lead(
                                    nom=ao.get('acheteur','AO sans acheteur'),
                                    entreprise=ao.get('acheteur',''),
                                    notes=f"AO: {ao.get('titre','')} | Ref: {ao.get('reference','')} | Limite: {ao.get('date_limite','')}",
                                    site_web=ao.get('lien_detail',''),
                                    source="marchespublics.gov.ma",
                                    statut="Nouveau", score=ao['score_pertinence'],
                                    prenom="",email="",telephone="",poste="",industrie="Autre",linkedin=""
                                )
                                st.success(f"✅ Lead créé pour : {ao.get('acheteur','—')}")
                else:
                    st.info("Aucun AO trouvé. Le site peut nécessiter un chargement JavaScript. Essayez d'augmenter le nombre de pages ou modifiez les filtres.")
                    st.markdown("""**💡 Conseil :** Le portail marchespublics.gov.ma charge parfois son contenu dynamiquement.
                    Vous pouvez visiter directement :
                    - [Consultations en cours](https://www.marchespublics.gov.ma/index.php?page=entreprise.EntrepriseAdvancedSearch&AllCons&EnCours&searchAnnCons)
                    """)

        # ── TAB 2 : URL générique ──
        with tab2:
            st.markdown("Entrez l'URL d'**un autre portail de marchés publics** pour détecter les AO automatiquement.")
            generic_url = st.text_input("URL du portail", placeholder="https://www.boamp.fr ou autre portail...")
            kws2 = st.text_input("Mots-clés pour le scoring", placeholder="logiciel, maintenance, conseil...", key="kws2")

            if st.button("🔍 Détecter les AO", use_container_width=True, key="btn_ao_generic"):
                if not generic_url:
                    st.error("Entrez une URL.")
                else:
                    if not generic_url.startswith("http"): generic_url = "https://" + generic_url
                    with st.spinner(f"Analyse de {generic_url}..."):
                        ao_list2, errs2 = scrape_generic_ao(generic_url)

                    if errs2:
                        for e in errs2: st.warning(f"⚠️ {e}")

                    if ao_list2:
                        st.success(f"✅ **{len(ao_list2)} opportunité(s)** détectée(s)")
                        for j, ao in enumerate(ao_list2[:30]):
                            ao['score_pertinence'] = score_ao(ao, kws2)
                        ao_list2.sort(key=lambda x: x['score_pertinence'], reverse=True)

                        for j, ao in enumerate(ao_list2[:20]):
                            with st.expander(f"📄 {ao.get('titre','')[:100]}"):
                                st.markdown(f"**⭐ Score :** {ao['score_pertinence']}/100")
                                if ao.get('acheteur'): st.markdown(f"**🏢 Acheteur :** {ao['acheteur']}")
                                if ao.get('date_limite'): st.markdown(f"**⏰ Limite :** {ao['date_limite']}")
                                if ao.get('lien_detail'): st.markdown(f"[🔗 Voir]({ao['lien_detail']})")
                                if st.button("💾 Importer", key=f"gen_imp_{j}"):
                                    add_lead(
                                        nom=ao.get('acheteur', ao.get('titre','AO')[:50]),
                                        entreprise=ao.get('acheteur',''),
                                        notes=f"AO: {ao.get('titre','')} | Limite: {ao.get('date_limite','')}",
                                        site_web=ao.get('lien_detail', generic_url),
                                        source=generic_url, statut="Nouveau",
                                        score=ao['score_pertinence'],
                                        prenom="",email="",telephone="",poste="",industrie="Autre",linkedin=""
                                    )
                                    st.success("✅ Lead importé !")
                    else:
                        st.info("Aucun AO détecté sur cette URL. Le site utilise peut-être du JavaScript (contenu dynamique).")

# ══ SCRAPER WEB ══════════════════════════════════════════════════════════════
elif page == "🌐 Scraper Web":
    st.markdown('<div class="page-title">🌐 Scraper Web — Contacts</div>', unsafe_allow_html=True)
    st.info("💡 Entrez des URLs de sites d'entreprises pour extraire emails, téléphones et infos de contact.")
    urls_raw = st.text_area("URLs (une par ligne)", height=120, placeholder="https://exemple.fr\nhttps://autre.com")
    if st.button("🚀 Lancer le Scraping", use_container_width=True):
        try:
            import requests; from bs4 import BeautifulSoup; import re, time
        except ImportError as ie:
            st.error(f"Module manquant : {ie}. Installez-le avec `pip install requests beautifulsoup4 lxml`"); st.stop()

        urls = [u.strip() for u in urls_raw.strip().split("\n") if u.strip()]
        if not urls: st.error("Aucune URL saisie."); st.stop()

        prog = st.progress(0); results = []
        HDRS = {"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language":"fr-FR,fr;q=0.9","Accept-Encoding":"gzip, deflate, br"}
        for i, url in enumerate(urls):
            if not url.startswith("http"): url = "https://" + url
            try:
                r = requests.get(url, headers=HDRS, timeout=15)
                soup = BeautifulSoup(r.content, "lxml")
                txt = soup.get_text()
                emails = list(set(re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", txt)))[:3]
                phones = list(set(re.findall(r"(?:\+212|\+33|0)[\s.-]?[1-9](?:[\s.-]?\d{2}){4}", txt)))[:2]
                title  = soup.title.string.strip() if soup.title and soup.title.string else url
                desc   = (soup.find("meta",attrs={"name":"description"}) or {}).get("content","")
                results.append({"url":url,"nom":title,"emails":emails,"phones":phones,"desc":desc[:200],"err":None})
            except Exception as e:
                results.append({"url":url,"nom":"","emails":[],"phones":[],"desc":"","err":str(e)})
            prog.progress((i+1)/len(urls)); time.sleep(0.5)
        prog.empty()

        for res in results:
            with st.expander(f"🌐 {res['url']}"):
                if res['err']: st.error(f"❌ {res['err']}")
                else:
                    st.write(f"**Entreprise:** {res['nom']}")
                    st.write(f"**Emails:** {', '.join(res['emails']) or '—'}")
                    st.write(f"**Téléphones:** {', '.join(res['phones']) or '—'}")
                    if res['desc']: st.caption(res['desc'])
                    if st.button("💾 Importer", key=f"imp_{res['url']}"):
                        add_lead(nom=res['nom'], email=res['emails'][0] if res['emails'] else "",
                                 telephone=res['phones'][0] if res['phones'] else "",
                                 entreprise=res['nom'], site_web=res['url'],
                                 notes=res['desc'], source="Scraping Web",
                                 prenom="",poste="",industrie="Autre",linkedin="",statut="Nouveau",score=30)
                        st.success("✅ Lead importé !")

# ══ CAMPAGNES EMAIL ══════════════════════════════════════════════════════════
elif page == "📧 Campagnes Email":
    st.markdown('<div class="page-title">📧 Campagnes Email</div>', unsafe_allow_html=True)
    st.warning("⚠️ Configurez SMTP dans un fichier `.env` à la racine pour l'envoi réel.")

    TEMPLATES = {
        "Prospection": {"sujet":"Collaboration - {{entreprise}}","corps":"<p>Bonjour {{prenom}},</p><p>Je me permets de vous contacter concernant {{entreprise}}...</p>"},
        "Relance":     {"sujet":"Suite à notre échange - {{entreprise}}","corps":"<p>Bonjour {{prenom}},</p><p>Je souhaitais faire suite à notre précédent échange...</p>"},
        "Offre":       {"sujet":"Offre exclusive pour {{entreprise}}","corps":"<p>Bonjour {{prenom}},</p><p>Nous avons une offre exclusive pour {{entreprise}} ce mois-ci...</p>"},
    }

    ca,cb = st.columns(2)
    with ca:
        st.subheader("✍️ Composer")
        tpl = st.selectbox("Template", ["Personnalisé"]+list(TEMPLATES.keys()))
        if tpl != "Personnalisé": dsujet,dcorps = TEMPLATES[tpl]['sujet'], TEMPLATES[tpl]['corps']
        else: dsujet,dcorps = "",""
        sujet = st.text_input("Sujet", value=dsujet)
        corps = st.text_area("Corps HTML", value=dcorps, height=180)
        st.caption("Variables : `{{nom}}` `{{prenom}}` `{{entreprise}}`")
    with cb:
        st.subheader("🎯 Cibler")
        fs2 = st.selectbox("Statut", ["Tous"]+LEAD_STATUSES, key="email_filter")
        df_c = get_leads(statut=fs2 if fs2!="Tous" else None)
        df_e = df_c[df_c['email'].notna() & (df_c['email']!='')]
        st.metric("Leads avec email", len(df_e))
        if not df_e.empty:
            st.dataframe(df_e[['nom','prenom','email','statut']].head(8), use_container_width=True, hide_index=True)

    if st.button("📤 Envoyer la Campagne", use_container_width=True):
        if not sujet or not corps: st.error("Remplissez le sujet et le corps.")
        elif df_e.empty: st.error("Aucun lead avec email.")
        else:
            import smtplib; from email.mime.multipart import MIMEMultipart; from email.mime.text import MIMEText
            smtp_user = os.getenv("SMTP_USER",""); smtp_pwd = os.getenv("SMTP_PASSWORD","")
            if not smtp_user:
                st.error("SMTP non configuré. Ajoutez SMTP_USER/SMTP_PASSWORD dans `.env`.")
            else:
                ok_c,err_c = 0,0; prog2 = st.progress(0)
                leads_list = df_e.to_dict('records')
                for i,lead in enumerate(leads_list):
                    b = corps.replace("{{nom}}",lead.get('nom','')).replace("{{prenom}}",lead.get('prenom','')).replace("{{entreprise}}",lead.get('entreprise',''))
                    try:
                        msg = MIMEMultipart("alternative"); msg["Subject"]=sujet; msg["From"]=smtp_user; msg["To"]=lead['email']
                        msg.attach(MIMEText(b,"html","utf-8"))
                        with smtplib.SMTP(os.getenv("SMTP_HOST","smtp.gmail.com"), int(os.getenv("SMTP_PORT","587"))) as s:
                            s.starttls(); s.login(smtp_user,smtp_pwd); s.sendmail(smtp_user,lead['email'],msg.as_string())
                        ok_c += 1
                    except: err_c += 1
                    prog2.progress((i+1)/len(leads_list))
                prog2.empty()
                st.success(f"✅ {ok_c} envoyé(s), ❌ {err_c} erreur(s)")

# ══ PARAMÈTRES ════════════════════════════════════════════════════════════════
elif page == "⚙️ Paramètres":
    st.markdown('<div class="page-title">⚙️ Paramètres</div>', unsafe_allow_html=True)

    st.subheader("📧 Configuration SMTP")
    st.code("SMTP_HOST=smtp.gmail.com\nSMTP_PORT=587\nSMTP_USER=votre@gmail.com\nSMTP_PASSWORD=mot_de_passe_app\nFROM_EMAIL=votre@gmail.com", language="bash")
    st.caption("Créez ce fichier `.env` à la racine du projet. Pour Gmail, utilisez un **mot de passe d'application**.")

    st.subheader("🗄️ Base de Données")
    st.code(f"Chemin : {DB_PATH}")
    df_all = get_leads()
    st.metric("Total leads en base", len(df_all))

    st.subheader("📊 Exporter")
    if not df_all.empty:
        csv = df_all.to_csv(index=False).encode('utf-8')
        st.download_button("⬇️ Télécharger CSV", csv, "leads_export.csv", "text/csv", use_container_width=True)

    st.subheader("⚠️ Zone de Danger")
    if st.button("🗑️ Vider tous les leads", type="secondary"):
        conn = db()
        conn.execute("DELETE FROM activites"); conn.execute("DELETE FROM leads")
        conn.commit(); conn.close()
        st.success("Base vidée."); st.rerun()

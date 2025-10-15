import streamlit as st
import os
import json
import uuid
from datetime import datetime
from langchain_core.messages import HumanMessage, AIMessage
from agents.agent import Agent

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import smtplib
import io
import re
import requests
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

# === Enregistrement de la conversation dans un fichier unique ===
def save_conversation_to_history(new_conversation):
    history_dir = "chat_histories"
    os.makedirs(history_dir, exist_ok=True)
    filename = datetime.now().strftime("%Y-%m-%d_%H-%M-%S.json")
    file_path = os.path.join(history_dir, filename)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(new_conversation, f, ensure_ascii=False, indent=4)
    return file_path

# === Sidebar avec bouton + historique ===
def render_sidebar_history():
    st.sidebar.markdown("## 💬 Nouvelle session")
    if st.sidebar.button("➕ Nouvelle conversation"):
        if "messages" in st.session_state and st.session_state.messages:
            save_conversation_to_history(st.session_state.messages)
        st.session_state.messages = []
        st.experimental_rerun()

    st.sidebar.markdown("---")
    st.sidebar.markdown("## 💾 Historiques sauvegardés")
    history_dir = "chat_histories"
    if not os.path.exists(history_dir):
        st.sidebar.info("Aucune conversation sauvegardée.")
        return

    files = sorted(os.listdir(history_dir), reverse=True)
    for file in files:
        file_path = os.path.join(history_dir, file)
        with open(file_path, "r", encoding="utf-8") as f:
            try:
                messages = json.load(f)
                if messages:
                    title = messages[0]["content"][:40] + "..."
                    with st.sidebar.expander(f"📁 {file.replace('.json','')}"):
                        for msg in messages:
                            role = "🤍 Vous" if msg["role"] == "user" else "🤖 Agent"
                            st.markdown(f"**{role}:** {msg['content']}")
            except:
                st.sidebar.error(f"Erreur lecture fichier {file}")

# === Extraction des images ===
def extract_image_urls(text):
    markdown_urls = re.findall(r'!\[.*?\]\((.*?)\)', text)
    html_urls = re.findall(r'<img[^>]+src="([^"]+)"', text)
    raw_urls = re.findall(r'(https?://[^\s]+)', text)
    return list(set(markdown_urls + html_urls + raw_urls))

# === Génération du PDF ===
def generate_pdf(file_path):
    c = canvas.Canvas(file_path, pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(100, y, "🎓 Propositions de voyage")
    y -= 40
    c.setFont("Helvetica", 11)

    for msg in st.session_state.messages:
        if msg["role"] != "assistant":
            continue

        content = msg["content"]
        image_urls = extract_image_urls(content)

        if "Jour" in content or "Hôtels Recommandés" in content:
            if y < 200:
                c.showPage()
                y = height - 50
                c.setFont("Helvetica", 11)

            lines = content.split("\n")
            for line in lines:
                line = line.strip()
                if len(line) == 0:
                    continue
                while len(line) > 110:
                    c.drawString(50, y, line[:110])
                    line = line[110:]
                    y -= 15
                    if y < 100:
                        c.showPage()
                        y = height - 50
                c.drawString(50, y, line)
                y -= 15
                if y < 100:
                    c.showPage()
                    y = height - 50

        for url in image_urls:
            try:
                response = requests.get(url, timeout=5)
                if "image" not in response.headers.get("Content-Type", ""):
                    continue
                image_data = io.BytesIO(response.content)
                image = ImageReader(image_data)
                img_width = 220
                img_height = 140
                if y < img_height + 60:
                    c.showPage()
                    y = height - 50
                c.drawImage(image, 50, y - img_height, width=img_width, height=img_height)
                y -= img_height + 10
                c.setFillColorRGB(0, 0, 1)
                display_url = url[:100] + "..." if len(url) > 100 else url
                c.drawString(50, y, f"🔗 {display_url}")
                c.setFillColorRGB(0, 0, 0)
                y -= 25
            except:
                c.setFillColorRGB(1, 0, 0)
                c.drawString(50, y, "[Image non disponible]")
                c.setFillColorRGB(0, 0, 0)
                y -= 20
    c.save()

# === Envoi du PDF par email ===

def send_email_with_conversation(to_email):
    from_email = "f.eddbibi2883@uca.ac.ma"
    from_password = "rxgw gxek cpow yixp"

    # 🔎 Ne garder que les propositions de l'agent avec images
    html = """
    <html>
    <head>
        <style>
            body { font-family: Arial, sans-serif; color: #333; }
            .section { margin-bottom: 30px; }
            .image { margin: 10px 0; }
            .url { color: #1a0dab; font-size: 14px; }
            .title { font-size: 16px; font-weight: bold; margin-top: 10px; }
        </style>
    </head>
    <body>
        <h2>🧳 Propositions de voyage de l'assistant</h2>
    """

    for msg in st.session_state.messages:
        if msg["role"] != "assistant":
            continue

        content = msg["content"]
        image_urls = extract_image_urls(content)

        # On ne garde que les messages utiles
        if not image_urls and "Jour" not in content and "Hôtels Recommandés" not in content:
            continue

        html += "<div class='section'>"

        # Ajouter le texte proprement
        lines = content.split("\n")
        for line in lines:
            if not line.strip():
                continue
            if not line.strip().startswith("http"):
                html += f"<p>{line.strip()}</p>"

        # Ajouter les images
        for url in image_urls:
            html += f"""
                <div class='image'>
                    <img src="{url}" width="300" style="border-radius: 8px; box-shadow: 0 2px 6px rgba(0,0,0,0.2);" />
                    <div class='url'>🔗 <a href="{url}">{url}</a></div>
                </div>
            """

        html += "</div>"

    html += "</body></html>"

    # ✉️ Création de l'email HTML
    message = MIMEMultipart("alternative")
    message["Subject"] = "🌍 Vos propositions de voyage personnalisées"
    message["From"] = from_email
    message["To"] = to_email
    part_html = MIMEText(html, "html")
    message.attach(part_html)

    # 📤 Envoi via SMTP Gmail
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(from_email, from_password)
        server.sendmail(from_email, to_email, message.as_string())


# === Historique temporaire pour rechargement ===
HISTORY_FILE = 'chat_history.json'

def save_history():
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(st.session_state.messages, f, ensure_ascii=False, indent=4)

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            try:
                st.session_state.messages = json.load(f)
            except json.JSONDecodeError:
                st.session_state.messages = []

# === Initialisation ===
def initialize():
    if "agent" not in st.session_state:
        st.session_state.agent = Agent()
    if "messages" not in st.session_state:
        load_history()

# === Zone de chat principale ===

def render_chat():

    
    st.title("💬 AI Travel Assistant")
    

    # 🧾 Afficher les anciens messages
    for msg in st.session_state.messages:
        with st.chat_message("user" if msg["role"] == "user" else "assistant"):
            st.markdown(msg["content"])

    # 📥 Champ de message utilisateur en bas
    user_input = st.chat_input("Tapez votre question de voyage ici...")
    if user_input:
        handle_user_message(user_input)

    # 🔽 ESPACE EN BAS avec question
    with st.container():
        st.divider()
        st.markdown("### ❓ Souhaitez-vous recevoir ces propositions par email ?")
        choix = st.radio("Sélectionnez une option :", ["Non", "Oui"], horizontal=True)

        if choix == "Oui":
            email = st.text_input("📧 Entrez votre adresse email")
            if st.button("Envoyer la conversation ✉️"):
                if email:
                    try:
                        send_email_with_conversation(email)
                        st.success("📤 Conversation envoyée avec succès !")
                    except Exception as e:
                        st.error(f"❌ Erreur lors de l'envoi : {e}")
                else:
                    st.warning("⚠️ Veuillez entrer une adresse email.")



# === Gestion message utilisateur ===
def handle_user_message(user_input):
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)
    conversation = []
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            conversation.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            conversation.append(AIMessage(content=msg["content"]))
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    try:
        result = st.session_state.agent.graph.invoke({"messages": conversation}, config=config)
        response = result["messages"][-1].content
    except Exception as e:
        response = f"❌ Error: {e}"
    st.session_state.messages.append({"role": "assistant", "content": response})
    with st.chat_message("assistant"):
        st.markdown(response)
    save_history()

# === Main ===
def main():
    initialize()
    render_sidebar_history()
    render_chat()

if __name__ == "__main__":
    main()
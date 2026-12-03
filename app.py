import streamlit as st

from agent import SupportChatbot
from database import create_tables
from fallback_model import FallbackModel
from keyword_model import KeywordModel
from ollama_model import OllamaModel
from settings import DB_FILE, INSTRUCTIONS, MODEL_NAME
from tools import CardShopTools

COURSE_MODEL = "Course model"
KEYWORDS_ONLY = "Keyword rules only"


def make_model(choice):
    if choice == KEYWORDS_ONLY:
        return KeywordModel()
    return FallbackModel(OllamaModel(MODEL_NAME), KeywordModel())


st.title("Card Shop")
choice = st.sidebar.radio("Model", [COURSE_MODEL, KEYWORDS_ONLY])
st.sidebar.caption("If Ollama is offline, the chat uses keyword rules.")

if "bot" not in st.session_state:
    create_tables(DB_FILE)
    st.session_state.bot = SupportChatbot(
        "Card Shop", INSTRUCTIONS, CardShopTools(DB_FILE), make_model(choice)
    )
    st.session_state.model_choice = choice

bot = st.session_state.bot
if choice != st.session_state.model_choice:
    bot.model = make_model(choice)
    st.session_state.model_choice = choice

chat_tab, staff_tab = st.tabs(["Chat", "Staff"])
with chat_tab:
    for message in bot.history:
        if message["role"] in ("user", "assistant"):
            with st.chat_message(message["role"]):
                st.markdown(message["content"].replace("$", "\\$"))

    question = st.chat_input("Ask about card stock, a pickup order, or a date change")
    if question:
        with st.spinner("Checking with the card shop..."):
            bot.respond(question)
        st.rerun()

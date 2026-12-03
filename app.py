import streamlit as st

from agent import SupportChatbot
from database import (
    all_inventory,
    all_orders,
    approve_request,
    create_tables,
    reject_request,
    set_card_stock,
    status_report,
    waiting_requests,
)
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

with staff_tab:
    if "notice" in st.session_state:
        st.info(st.session_state.pop("notice"))

    st.subheader("Pickup date requests")
    waiting = waiting_requests(DB_FILE)
    if not waiting:
        st.write("No pickup changes are waiting for approval.")
    for request in waiting:
        number = request["number"]
        details, approve, reject = st.columns([4, 1, 1])
        details.text(
            f"Request {number}: move order {request['order_id']} to {request['new_value']}"
        )
        if approve.button("Approve", key=f"approve{number}"):
            st.session_state.notice = approve_request(DB_FILE, number)
            st.rerun()
        if reject.button("Reject", key=f"reject{number}"):
            st.session_state.notice = reject_request(DB_FILE, number)
            st.rerun()

    st.subheader("Pickup orders")
    st.dataframe(all_orders(DB_FILE), hide_index=True)
    st.subheader("Orders by status")
    st.dataframe(status_report(DB_FILE), hide_index=True)

    st.subheader("Card inventory")
    inventory = all_inventory(DB_FILE)
    if inventory:
        st.dataframe(inventory, hide_index=True)
        with st.form("update_stock"):
            card = st.selectbox(
                "Card printing",
                inventory,
                format_func=lambda row: (
                    f"{row['card_name']} — {row['set_name']} #{row['card_number']}"
                ),
            )
            stock = st.number_input("New stock count", min_value=0, step=1, value=None)
            if st.form_submit_button("Save stock"):
                if stock is None:
                    st.warning("Enter the new stock count.")
                elif set_card_stock(
                    DB_FILE, card["set_name"], card["card_number"], stock
                ):
                    st.session_state.notice = f"Stock count saved: {stock}."
                    st.rerun()
                else:
                    st.warning("That printing is no longer in inventory.")
    else:
        st.write("No cards in inventory.")

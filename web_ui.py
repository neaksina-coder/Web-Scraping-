import streamlit as st

from website_qa import DATA_FILE, WebsiteQA


st.set_page_config(
    page_title="Passerelles Website Explorer",
    page_icon="🌐",
    layout="wide",
)

st.title("Passerelles Website Explorer")
st.caption("Ask questions from all_pages_data.json in your browser")

with st.expander("Display settings", expanded=True):
    answer_language = st.selectbox(
        "Answer language",
        ["English", "Khmer"],
        index=1,
        help="Choose whether the assistant response appears in English or Khmer.",
    )
output_language = "km" if answer_language == "Khmer" else "en"

try:
    qa = WebsiteQA(DATA_FILE)
except Exception as error:
    st.error(f"Failed to load data: {error}")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Ask anything about the scraped website data. Example: What is the contact info in Cambodia?",
        }
    ]

quick_cols = st.columns(3)
quick_prompts = [
    "What is the contact info in Cambodia?",
    "Show Our Values in the mission page.",
    "What does Vietnam page say about training?",
]

for i, prompt in enumerate(quick_prompts):
    if quick_cols[i].button(prompt, use_container_width=True):
        st.session_state.messages.append({"role": "user", "content": prompt})
        answer = qa.ask(prompt, output_language=output_language)
        st.session_state.messages.append({"role": "assistant", "content": answer})
        st.rerun()

st.divider()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

user_question = st.chat_input("Ask about sections, contacts, values, or training...")
if user_question:
    st.session_state.messages.append({"role": "user", "content": user_question})
    answer = qa.ask(user_question, output_language=output_language)
    st.session_state.messages.append({"role": "assistant", "content": answer})
    st.rerun()

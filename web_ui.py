import streamlit as st

from website_qa import DATA_FILE, WebsiteQA


st.set_page_config(
    page_title="Passerelles Website Explorer",
    page_icon="🌐",
    layout="wide",
)

st.title("Passerelles Website Explorer")
st.caption("Ask questions from all_pages_data.json in your browser")


def get_answer_result(qa: WebsiteQA, question: str, output_language: str) -> dict:
    # Backward compatibility for environments that still run an older WebsiteQA class.
    if hasattr(qa, "ask_with_metadata"):
        return qa.ask_with_metadata(question, output_language=output_language)

    answer_text = qa.ask(question, output_language=output_language)
    return {
        "success": True,
        "data": {
            "answer_text": answer_text,
            "confidence": None,
            "source": None,
            "other_possible_pages": [],
        },
    }


def render_assistant_metadata(metadata: dict):
    if not metadata:
        return

    confidence = metadata.get("confidence") or {}
    source = metadata.get("source") or {}

    label = confidence.get("label")
    score = confidence.get("score")
    if label and score is not None:
        st.caption(f"Confidence: {label} ({score}/100)")

    with st.expander("Source citation", expanded=False):
        if source.get("title"):
            st.markdown(f"**Page:** {source['title']}")
        if source.get("matched_section"):
            st.markdown(f"**Section:** {source['matched_section']}")
        if source.get("url"):
            st.markdown(f"**URL:** [{source['url']}]({source['url']})")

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
            "metadata": None,
        }
    ]

quick_cols = st.columns(2)
quick_prompts = [
    "What is the contact info in Cambodia?",
    "Show Our Values in the mission page.",
    "What does Vietnam page say about training?",
    "What does the Cambodia page say about training?",
     
]

for i, prompt in enumerate(quick_prompts):
    if quick_cols[i % len(quick_cols)].button(prompt, use_container_width=True):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.spinner("Generating answer..."):
            result = get_answer_result(qa, prompt, output_language)

        if result.get("success"):
            data = result.get("data", {})
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": data.get("answer_text", ""),
                    "metadata": data,
                }
            )
        else:
            error = result.get("error", {})
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": error.get("message", "An unexpected error occurred."),
                    "metadata": None,
                }
            )
        st.rerun()

st.divider()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            render_assistant_metadata(msg.get("metadata"))

user_question = st.chat_input("Ask about sections, contacts, values, or training...")
if user_question:
    st.session_state.messages.append({"role": "user", "content": user_question})
    with st.spinner("Generating answer..."):
        result = get_answer_result(qa, user_question, output_language)

    if result.get("success"):
        data = result.get("data", {})
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": data.get("answer_text", ""),
                "metadata": data,
            }
        )
    else:
        error = result.get("error", {})
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": error.get("message", "An unexpected error occurred."),
                "metadata": None,
            }
        )
    st.rerun()

import boto3
from botocore.exceptions import BotoCoreError, ClientError
import streamlit as st

MODEL_ID = "openai.gpt-oss-120b-1:0"

st.set_page_config(page_title="Bedrock Stream Chat", layout="centered")
st.title("gpt-oss-120b Stream Chat")


@st.cache_resource
def get_client():
    # Uses your default AWS credentials and region, matching boto3.client("bedrock-runtime").
    return boto3.client("bedrock-runtime")


def stream_reply(client, messages: list[dict], max_tokens: int, stats: dict):
    response = client.converse_stream(
        modelId=MODEL_ID,
        messages=messages,
        inferenceConfig={"maxTokens": max_tokens},
    )
    for event in response.get("stream", []):
        delta = event.get("contentBlockDelta", {}).get("delta", {})
        if "text" in delta:
            yield delta["text"]
        elif "reasoningContent" in delta:
            reasoning_text = delta["reasoningContent"].get("text")
            if reasoning_text:
                stats["reasoning"] += reasoning_text

        if "metadata" in event:
            stats["usage"] = event["metadata"].get("usage")


with st.sidebar:
    max_tokens = st.slider("Max tokens", 128, 4096, 512, step=128)
    show_reasoning = st.checkbox("Show reasoning", value=False)
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["text"])
        if msg.get("reasoning") and show_reasoning:
            with st.expander("Reasoning"):
                st.markdown(msg["reasoning"])
        if msg.get("usage"):
            u = msg["usage"]
            st.caption(f"[{u['inputTokens']} in, {u['outputTokens']} out]")

if prompt := st.chat_input("Ask something..."):
    st.session_state.messages.append({"role": "user", "text": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    api_messages = [
        {"role": m["role"], "content": [{"text": m["text"]}]}
        for m in st.session_state.messages
    ]

    with st.chat_message("assistant"):
        stats = {"usage": None, "reasoning": ""}
        try:
            reply = st.write_stream(
                stream_reply(get_client(), api_messages, max_tokens, stats)
            )
            if stats["reasoning"] and show_reasoning:
                with st.expander("Reasoning"):
                    st.markdown(stats["reasoning"])
            if stats["usage"]:
                u = stats["usage"]
                st.caption(f"[{u['inputTokens']} in, {u['outputTokens']} out]")

            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "text": reply,
                    "reasoning": stats["reasoning"],
                    "usage": stats["usage"],
                }
            )
        except (ClientError, BotoCoreError) as err:
            st.session_state.messages.pop()
            st.error(f"Bedrock error: {err}")
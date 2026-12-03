import streamlit as st
from pydantic import BaseModel
import os
from systemmessages import QUERY_STRUCTURING
from typing import Optional
import langsmith as ls
from langsmith import Client,traceable



    
class userinputstructure(BaseModel):
    wants_ppt: bool
    topic: Optional[str] = None
    num_slides: Optional[int] = None


st.set_page_config(
    page_title="Presently",
    page_icon="logo.png"
)


st.title("Presently - your presentation assistant")

with st.sidebar:
    st.header("🔑 API Keys")

    openai_api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        placeholder="sk-..."
    )

    tavily_api_key = st.text_input(
        "Tavily API Key",
        type="password",
        placeholder="tvly-..."
    )

    st.divider()

    st.subheader("LangSmith")
    st.caption("Optional — enable this if you want to view traces.")



if not openai_api_key or not tavily_api_key:
    st.info("Please enter both API keys to continue.")
    st.stop()

os.environ["TAVILY_API_KEY"] = tavily_api_key

os.environ["LANGSMITH_API_KEY"] = st.secrets["LANGSMITH_API_KEY"]
os.environ["LANGSMITH_TRACING"] = "true"
os.environ["LANGSMITH_TRACING_V2"] = "true"

os.environ["LANGSMITH_AGENT_ID"] = st.secrets["LANGSMITH_AGENT_ID"]
os.environ["LANGSMITH_AGENT_ENVIRONMENT"] = (
    st.secrets["LANGSMITH_AGENT_ENVIRONMENT"]
)

# Remove conflicting legacy project destinations
os.environ.pop("LANGSMITH_PROJECT", None)
os.environ.pop("LANGCHAIN_PROJECT", None)
os.environ.pop("LANGCHAIN_SESSION", None)



langsmith_client = Client(
    api_key=st.secrets["LANGSMITH_API_KEY"],
    api_url="https://api.smith.langchain.com"
)

@traceable(
    name="Presently-Connection-Test",
    client=langsmith_client
)
def test_langsmith():
    return "Agent tracing successful!"

if st.sidebar.button("Test LangSmith"):
    try:
        result = test_langsmith()
        langsmith_client.flush(timeout=15)
        st.success(result)

    except Exception as e:
        st.error(f"Tracing error: {repr(e)}")

        

from main import app
import react
from react import tools
tavily_tool=tools[0]

react.initialize_llms(openai_api_key)


if 'message_history' not in st.session_state:
    st.session_state['message_history']=[
       {
          "role": "assistant",
            "content": "👋 Hi! I'm Presently, your PPT Assistant.\n\nTell me a topic and how many slides you want, and I'll create a presentation for you.\n\nFor example: **Create a 5-slide presentation about Artificial Intelligence.**",
            "sources": [],
       }
    ]




for message in st.session_state['message_history']:
    with st.chat_message(message['role']):
        st.text(message['content'])




user_input=st.chat_input('Type here')





structured_llm=react.llm.with_structured_output(userinputstructure)


if user_input:
    st.session_state['message_history'].append({'role':'user','content':user_input})
    with st.chat_message('user'):
        st.text(user_input)

    
    query_object=structured_llm.invoke([
        {
            "role": "system",
            "content": QUERY_STRUCTURING.format(
                conversation=st.session_state['message_history']
            )
        }
        ])
    
    if query_object.wants_ppt and query_object.topic and query_object.num_slides:

        assistant_message = (
        f"Generating a {query_object.num_slides}-slide presentation "
        f"on **{query_object.topic}**..."
        )

        # call the ppt agent
        st.session_state['message_history'].append({'role':'assistant','content':assistant_message})
        with st.chat_message('assistant'):
           st.markdown(assistant_message)



        with st.spinner("Generating your presentation..."):
            try:
                with ls.tracing_context(
                    enabled=True,
                    client=langsmith_client,
                    tags=["Presently", "PPT-Generation"],
                    metadata={
                        "topic": query_object.topic,
                        "num_slides": query_object.num_slides
                    }
                ):
                    result = app.invoke(
                        {
                            "topic": query_object.topic,
                            "num_slides": query_object.num_slides,
                            "messages": []
                        },
                        config={
                            "run_name": "Presently-PPT-Generation"
                        }
                    )

                langsmith_client.flush(timeout=30)

                st.success("Presentation generated successfully!")

            except Exception as e:
                st.error(f"Presentation generation failed: {repr(e)}")
                raise

        with open("final_output.pptx", "rb") as file:
           ppt_data = file.read()

        st.success("Presentation generated successfully!")

        st.download_button(
        label="📥 Download PowerPoint",
        data=ppt_data,
        file_name="VPPT_Presentation.pptx",
        mime="application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )




    else:
     
     ai_msg = react.llmbt.invoke(st.session_state['message_history'])
     if ai_msg.tool_calls:
       tool_msgs = [{"role": "tool", "content": str(tavily_tool.invoke(tc["args"])), "tool_call_id": tc["id"]} for tc in ai_msg.tool_calls]
       ai_msg = react.llmbt.invoke(st.session_state['message_history'] + [ai_msg] + tool_msgs)
     output = ai_msg.content
     st.session_state['message_history'].append({'role':'assistant','content':output})


     with st.chat_message('assistant'):
        st.markdown(output)





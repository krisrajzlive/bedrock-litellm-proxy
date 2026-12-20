"""Ask a question with LangChain, through the local LiteLLM proxy.

    python ask_langchain.py "your question" [model] [summary-model]

Runs two chained steps: a Bedrock model answers the question, then a local
Ollama model summarises that answer.
"""

import sys

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_openai import ChatOpenAI

from ask import proxy_key


def main():
    if len(sys.argv) < 2:
        sys.exit('Usage: python ask_langchain.py "your question" [model] [summary-model]')

    key = proxy_key()

    def model(name):
        # "OpenAI" here is the request format. The proxy decides where the model runs.
        return ChatOpenAI(
            base_url="http://localhost:4000",
            api_key=key,
            model=name,
            max_tokens=500,
            timeout=90,
        )

    llm = model(sys.argv[2] if len(sys.argv) > 2 else "nova-micro")
    summary_llm = model(sys.argv[3] if len(sys.argv) > 3 else "ollama-qwen")

    answer = (
        ChatPromptTemplate.from_messages(
            [
                ("system", "You are a patient teacher. Use plain language, under 100 words."),
                ("human", "{question}"),
            ]
        )
        | llm
        | StrOutputParser()
    )
    summary = (
        ChatPromptTemplate.from_template("Summarise this in one short sentence:\n\n{answer}")
        | summary_llm
        | StrOutputParser()
    )
    # The second step receives the first step's answer
    chain = RunnablePassthrough.assign(answer=answer).assign(summary=summary)

    result = chain.invoke({"question": sys.argv[1]})

    # Models can return characters the Windows console cannot show
    sys.stdout.reconfigure(errors="replace")
    print(result["answer"])
    print("\nIn one sentence:", result["summary"])


if __name__ == "__main__":
    main()

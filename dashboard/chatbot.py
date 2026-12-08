
# dashboard/chatbot.py

import json
import streamlit as st
import pandas as pd
from openai import OpenAI

from dashboard_data import (
    orders_dashboard,
    category_summary,
    seller_summary,
)


# =====================================================
# GROQ CLIENT
# =====================================================

def get_groq_client():

    api_key = st.secrets.get("GROQ_API_KEY")

    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is missing from Streamlit secrets."
        )

    return OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1"
    )


MODEL_NAME = "openai/gpt-oss-120b"


# =====================================================
# DATA ANALYSIS FUNCTIONS
# =====================================================

def calculate_metric(intent):

    # Delivered orders
    delivered = orders_dashboard[
        orders_dashboard[
            "order_delivered_customer_date"
        ].notna()
    ]

    # Late delivered orders
    late_orders = delivered[
        delivered["delivery_delay_days"] > 0
    ]

    # -------------------------------------------------
    # LATE DELIVERY RATE
    # -------------------------------------------------

    if intent == "late_delivery_rate":

        total_delivered = len(delivered)
        total_late = len(late_orders)

        rate = (
            total_late / total_delivered * 100
            if total_delivered > 0
            else 0
        )

        return {
            "metric": "Late Delivery Rate",
            "delivered_orders": total_delivered,
            "late_deliveries": total_late,
            "late_delivery_rate": round(rate, 2),
            "formula": (
                "Late delivered orders / "
                "Total delivered orders * 100"
            )
        }

    # -------------------------------------------------
    # TOTAL ORDERS
    # -------------------------------------------------

    elif intent == "total_orders":

        return {
            "metric": "Total Orders",
            "total_orders": int(
                orders_dashboard["order_id"].nunique()
            )
        }

    # -------------------------------------------------
    # DELIVERED ORDERS
    # -------------------------------------------------

    elif intent == "delivered_orders":

        return {
            "metric": "Delivered Orders",
            "delivered_orders": len(delivered)
        }

    # -------------------------------------------------
    # TOTAL SALES
    # -------------------------------------------------

    elif intent == "total_sales":

        sales = orders_dashboard[
            "order_revenue"
        ].sum()

        return {
            "metric": "Total Sales Value",
            "total_sales": round(float(sales), 2),
            "currency": "BRL"
        }

    # -------------------------------------------------
    # AVERAGE REVIEW
    # -------------------------------------------------

    elif intent == "average_review":

        avg_review = orders_dashboard[
            "review_score"
        ].mean()

        return {
            "metric": "Average Review Score",
            "average_review_score": round(
                float(avg_review), 2
            ),
            "scale": "1 to 5"
        }

    # -------------------------------------------------
    # TOP PRODUCT CATEGORY
    # -------------------------------------------------

    elif intent == "top_category":

        top_category = (
            category_summary
            .sort_values(
                "revenue",
                ascending=False
            )
            .iloc[0]
        )

        return {
            "metric": "Top Product Category",
            "category": str(
                top_category["product_category_name"]
            ),
            "revenue": round(
                float(top_category["revenue"]), 2
            )
        }

    # -------------------------------------------------
    # TOP SELLER
    # -------------------------------------------------

    elif intent == "top_seller":

        top_seller = (
            seller_summary
            .sort_values(
                "revenue",
                ascending=False
            )
            .iloc[0]
        )

        return {
            "metric": "Top Seller",
            "seller_id": str(
                top_seller["seller_id"]
            ),
            "revenue": round(
                float(top_seller["revenue"]), 2
            )
        }

    # -------------------------------------------------
    # UNSUPPORTED QUESTION
    # -------------------------------------------------

    else:

        return {
            "metric": "Unsupported",
            "message": (
                "This question is not supported "
                "by the current chatbot."
            )
        }


# =====================================================
# QUESTION CLASSIFICATION
# =====================================================

def classify_question(question):

    client = get_groq_client()

    system_prompt = """
You are an intent classifier for an Olist e-commerce
analytics chatbot.

Classify the user's question into exactly one intent.

Available intents:

late_delivery_rate
total_orders
delivered_orders
total_sales
average_review
top_category
top_seller
unsupported

Rules:

- Late delivery rate questions -> late_delivery_rate
- Number of all orders -> total_orders
- Number of delivered orders -> delivered_orders
- Total revenue or sales -> total_sales
- Average review score -> average_review
- Best category by revenue -> top_category
- Best seller by revenue -> top_seller
- Anything else -> unsupported

Return ONLY valid JSON in this format:

{"intent": "late_delivery_rate"}
"""

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": question
            }
        ],
        temperature=0
    )

    content = response.choices[0].message.content

    result = json.loads(content)

    allowed_intents = {
        "late_delivery_rate",
        "total_orders",
        "delivered_orders",
        "total_sales",
        "average_review",
        "top_category",
        "top_seller",
        "unsupported"
    }

    intent = result.get("intent", "unsupported")

    if intent not in allowed_intents:
        intent = "unsupported"

    return intent


# =====================================================
# GENERATE NATURAL LANGUAGE ANSWER
# =====================================================

def generate_answer(question, data_result):

    client = get_groq_client()

    system_prompt = """
You are Olist AI Analyst.

Answer questions about the Brazilian Olist
e-commerce dataset.

Important rules:

1. Use ONLY the supplied calculated results.
2. Never invent or modify numerical values.
3. Explain the calculation formula when relevant.
4. Keep answers clear, concise, and professional.
5. Use bullet points when presenting multiple metrics.
6. If the supplied result says Unsupported,
   politely explain that the chatbot does not
   currently support that question.
7. Do not claim to have performed calculations
   that are not shown in the supplied results.
"""

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": (
                    f"Question: {question}\n\n"
                    f"Calculated dataset results:\n"
                    f"{json.dumps(data_result, indent=2)}"
                )
            }
        ],
        temperature=0.2
    )

    return response.choices[0].message.content


# =====================================================
# CHATBOT PAGE
# =====================================================

def render_chatbot():

    st.title("🤖 Olist AI Analyst")

    st.markdown(
        """
        Ask questions about Olist sales, orders,
        product categories, sellers, and delivery.
        """
    )

    st.caption(
        "Answers are generated from calculated dataset results."
    )

    # Initialize chat history
    if "olist_chat_history" not in st.session_state:

        st.session_state.olist_chat_history = []

    # Clear chat button
    if st.button("🗑️ Clear Chat"):

        st.session_state.olist_chat_history = []

        st.rerun()

    # Display previous messages
    for message in st.session_state.olist_chat_history:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

    # User input
    question = st.chat_input(
        "Ask your question about Olist..."
    )

    if question:

        # Display user question
        st.session_state.olist_chat_history.append(
            {
                "role": "user",
                "content": question
            }
        )

        with st.chat_message("user"):

            st.markdown(question)

        # Generate chatbot response
        with st.chat_message("assistant"):

            with st.spinner(
                "Analyzing Olist dataset..."
            ):

                try:

                    # Step 1: Understand question
                    intent = classify_question(
                        question
                    )

                    # Step 2: Calculate exact metrics
                    data_result = calculate_metric(
                        intent
                    )

                    # Step 3: Generate answer
                    answer = generate_answer(
                        question,
                        data_result
                    )

                    st.markdown(answer)

                except Exception as e:

                    answer = (
                        "Sorry, I encountered an error "
                        "while processing your question. "
                        "Please try again.\n\n"
                        f"Error: {str(e)}"
                    )

                    st.error(answer)

        # Save assistant response
        st.session_state.olist_chat_history.append(
            {
                "role": "assistant",
                "content": answer
            }
        )

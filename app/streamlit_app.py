"""Streamlit demo app for BVC-RAG (placeholder)."""


def main():
    try:
        import streamlit as st
    except ImportError:
        print("Streamlit not installed. Run: uv sync")
        return

    st.set_page_config(page_title="BVC-RAG", page_icon="📊", layout="wide")
    st.title("BVC-RAG — Assistant Bourse de Casablanca")
    st.info("Application en cours de construction. Revenez bientôt !")


if __name__ == "__main__":
    main()

from pyngrok import ngrok

# Expose Streamlit default port
public_url = ngrok.connect(8501)
print("Public URL:", public_url)
import os

import requests
import streamlit as st

URL = os.getenv("API_BASE_URL","http://127.0.0.1:8000").rstrip("/")


def request(path,params=None,body=None):
    try:
        result = requests.request("GET" if body is None else "POST",URL+path,
                                  params=params,json=body,timeout=(4,90))
        result.raise_for_status()
        return result.json()
    except requests.RequestException as exc:
        reason = "API bağlantısı kurulamadı. Servisleri ve MySQL durumunu kontrol edin."
        if exc.response is not None:
            try:
                reason = str(exc.response.json()["detail"])
            except (KeyError,ValueError):
                pass
        st.error(reason)
        st.stop()


@st.cache_data(ttl=60,show_spinner=False)
def cached(path,params):
    return request(path,params)


def get(path,**params):
    fetch = cached if path.startswith(("/stats/","/stores","/benchmarks/")) else request
    return fetch(path,params)

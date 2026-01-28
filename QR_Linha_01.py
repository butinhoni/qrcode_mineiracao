import streamlit as st
from datetime import datetime
import pandas as pd
import urllib.parse
from pathlib import Path
import yaml

# ======================================================
# CONFIGURAÇÃO
# ======================================================
st.set_page_config(page_title="Controle de Paradas", layout="centered")

try:
    empresa = st.request.host.split(".")[0]
except:
    empresa = "default"

WHATS_NUMBER = "99"  # mantido, mas não usado (link indefinido p/ grupo)
CONFIG_PATH = Path("motivos.yaml")

DB_PATH = Path("BD/paradas.csv")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

AUTO_RESET_SECONDS = 5

# Se quiser ligar um “modo inspeção” pra debug, troque pra True
DEBUG_CONFIG = False

# ======================================================
# IDENTIFICA LINHA / EQUIPAMENTO VIA URL
# Ex: http://localhost:8501/?linha=01
# ======================================================
params = st.query_params

linha_raw = params.get("linha", "01")
linha_raw = linha_raw[0] if isinstance(linha_raw, list) else linha_raw
linha_raw = str(linha_raw).strip()

linha_fmt = linha_raw.zfill(2) if linha_raw.isdigit() else linha_raw
EQUIPAMENTO = f"Linha {linha_fmt}"

# ======================================================
# SESSION STATE
# ======================================================
if "finalizado" not in st.session_state:
    st.session_state.finalizado = False

if "whats_link" not in st.session_state:
    st.session_state.whats_link = ""

if "final_msg_title" not in st.session_state:
    st.session_state.final_msg_title = ""

# ======================================================
# FUNÇÕES
# ======================================================
def carregar_db():
    if DB_PATH.exists():
        try:
            return pd.read_csv(DB_PATH)
        except Exception:
            pass
    return pd.DataFrame(columns=["empresa","equipamento","tipo","data_hora","motivo","comentario"])

def extrair_macro(motivo: str) -> str:
    # Espera "Macro | Detalhe"
    if not isinstance(motivo, str):
        return ""
    partes = [p.strip() for p in motivo.split("|", 1)]
    return partes[0] if partes else ""



def salvar_registro(df, empresa, equipamento, tipo, motivo, comentario, dt):
    novo = {
        "empresa": empresa,
        "equipamento": equipamento,
        "tipo": tipo,
        "data_hora": dt.isoformat(),
        "motivo": motivo,
        "comentario": comentario
    }
    df = pd.concat([df, pd.DataFrame([novo])], ignore_index=True)
    df.to_csv(DB_PATH, index=False)
    return df


def estado_atual(df, equipamento):
    df_eq = df[df["equipamento"] == equipamento]
    if df_eq.empty:
        return "LIBERADO", None
    ultimo = df_eq.iloc[-1]
    return ultimo["tipo"], ultimo


def montar_link_whats(msg: str) -> str:
    return f"https://wa.me/?text={urllib.parse.quote(msg)}"


def carregar_config_motivos():
    padrao = {
        "habilitarDropdown": True,
        "motivosParada": {},
        "motivosLiberacao": {}
    }
    if not CONFIG_PATH.exists():
        return padrao
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        return {**padrao, **cfg}
    except Exception:
        return padrao


def dropdown_macro_detalhe(titulo_macro: str, titulo_detalhe: str, motivos_dict: dict):
    """
    2 dropdowns: Macro (chaves) -> Detalhe (lista do macro)
    Retorna (macro, detalhe, valor_final):
      valor_final: "Macro | Detalhe" ou "Macro | Outros" ou ""
    """
    macros = list(motivos_dict.keys()) if isinstance(motivos_dict, dict) else []
    macro_opcoes = ["Selecione..."] + macros
    macro = st.selectbox(titulo_macro, macro_opcoes, index=0)

    detalhe = "Selecione..."
    if macro != "Selecione...":
        detalhes = motivos_dict.get(macro, []) or []
        detalhe_opcoes = ["Selecione..."] + detalhes
        detalhe = st.selectbox(titulo_detalhe, detalhe_opcoes, index=0)

    valor_final = ""
    if macro != "Selecione..." and detalhe != "Selecione...":
        if isinstance(detalhe, str) and detalhe.lower().startswith("outros"):
            valor_final = f"{macro} | Outros"
        else:
            valor_final = f"{macro} | {detalhe}"

    return macro, detalhe, valor_final


# ======================================================
# CARREGA DADOS / CONFIG
# ======================================================
df = carregar_db()
cfg = carregar_config_motivos()

if DEBUG_CONFIG:
    st.info("🧪 Modo inspeção (DEBUG_CONFIG=True)")
    st.write("CWD:", Path.cwd())
    st.write("CONFIG_PATH:", CONFIG_PATH.resolve())
    st.write("Existe motivos.yaml?", CONFIG_PATH.exists())
    st.write("Chaves cfg:", list(cfg.keys()))
    st.write("Tipo motivosParada:", type(cfg.get("motivosParada")).__name__)
    st.write("Tipo motivosLiberacao:", type(cfg.get("motivosLiberacao")).__name__)
    st.write("Macros Parada:", list((cfg.get("motivosParada") or {}).keys()))
    st.write("Macros Liberação:", list((cfg.get("motivosLiberacao") or {}).keys()))

estado, ultimo = estado_atual(df, EQUIPAMENTO)

agora = datetime.now()
hora_str = agora.strftime("%d/%m/%Y %H:%M")

habilitar = bool(cfg.get("habilitarDropdown", True))

# ======================================================
# TELA FINAL
# ======================================================
if st.session_state.finalizado:
    st.success(st.session_state.final_msg_title)
    st.link_button("📲 Abrir WhatsApp e enviar", st.session_state.whats_link)
    st.info("Após enviar no WhatsApp, feche esta tela.")

    st.markdown(
        f"""
        <script>
        setTimeout(() => {{
            window.location.reload();
        }}, {AUTO_RESET_SECONDS * 1000});
        </script>
        """,
        unsafe_allow_html=True
    )
    st.stop()

# ======================================================
# PARADA
# ======================================================
if estado != "PARADA":
    st.title("🚨 Registrar Paralisação")
    st.markdown(f"## {EQUIPAMENTO}")
    st.markdown(f"**Início:** {hora_str}")

    motivos_parada = cfg.get("motivosParada", {}) if habilitar else {}
    if not motivos_parada:
        st.error("⚠️ Nenhum motivo de PARADA carregado. Verifique o arquivo motivos.yaml.")
        st.stop()

    macro, detalhe, motivo_final = dropdown_macro_detalhe(
        "Motivo",
        "Motivo (detalhado)",
        motivos_parada
    )

    comentario = st.text_area(
        "Observação (opcional)",
        placeholder="Detalhes adicionais…",
        height=90
    )

    if st.button("Registrar paralisação"):
        if not motivo_final:
            st.warning("Selecione o motivo macro e o motivo detalhado.")
            st.stop()

        if motivo_final.endswith("| Outros") and not (comentario or "").strip():
            st.warning("Para 'Outros', descreva na Observação.")
            st.stop()

        df = salvar_registro(df, empresa, EQUIPAMENTO, "PARADA", motivo_final, comentario, agora)

        msg = (
            "🚨 PARALISAÇÃO 🚨\n\n"
            f" {EQUIPAMENTO}\n"
            f"Início: {hora_str}\n"
            f"Motivo: {motivo_final}"
        )
        if comentario and comentario.strip():
            msg += f"\nObs: {comentario.strip()}"

        st.session_state.whats_link = montar_link_whats(msg)
        st.session_state.final_msg_title = "Paralisação registrada com sucesso ✅"
        st.session_state.finalizado = True
        st.rerun()

# ======================================================
# LIBERAÇÃO
# ======================================================
else:
    inicio = pd.to_datetime(ultimo["data_hora"])
    duracao = datetime.now() - inicio

    st.title("✅ Registrar Liberação")
    st.markdown(f"**Equipamento:** {EQUIPAMENTO}")

    st.subheader("📝 Última paralisação registrada")
    st.markdown(f"**Motivo:** {ultimo['motivo']}")

    if isinstance(ultimo.get("comentario"), str) and ultimo["comentario"].strip():
        st.markdown(f"**Observações:** {ultimo['comentario']}")

    st.markdown(f"**Parado desde:** {inicio.strftime('%d/%m/%Y %H:%M')}")
    st.markdown(f"**Duração:** {str(duracao).split('.')[0]}")

    motivos_lib = cfg.get("motivosLiberacao", {}) if habilitar else {}
    if not motivos_lib:
        st.error("⚠️ Nenhum motivo de LIBERAÇÃO carregado. Verifique o 'motivosLiberacao' no motivos.yaml.")
        st.stop()

    # ======================================================
    # Macro vem do motivo da PARADA (não escolhe de novo)
    # ======================================================
    macro_parada = extrair_macro(ultimo.get("motivo"))
    if not macro_parada:
        st.error("⚠️ Não consegui identificar o macro do motivo da parada. Verifique o formato: 'Macro | Detalhe'.")
        st.stop()

    # Busca ações detalhadas do mesmo macro
    acoes_detalhadas = motivos_lib.get(macro_parada, []) or []

    # Se não existir macro equivalente na liberação, cai num fallback
    if not acoes_detalhadas:
        st.warning("⚠️ Não existe ação cadastrada para esse macro. Vou usar 'Outros'.")
        acoes_detalhadas = ["Outros (descrever)"]

    acao_opcoes = ["Selecione..."] + acoes_detalhadas
    acao_detalhe = st.selectbox("Ação", acao_opcoes, index=0)

    comentario = st.text_area(
        "Observação (opcional)",
        placeholder="Detalhes da liberação…",
        height=90
    )

    if st.button("Registrar liberação"):
        if acao_detalhe == "Selecione...":
            st.warning("Selecione a ação detalhada.")
            st.stop()

        acao_final = f"{macro_parada} | {acao_detalhe}"

        if acao_detalhe.lower().startswith("outros") and not (comentario or "").strip():
            st.warning("Para 'Outros', descreva na Observação.")
            st.stop()

        df = salvar_registro(df, empresa, EQUIPAMENTO, "LIBERACAO", acao_final, comentario, agora)

        msg = (
            "✅ LIBERAÇÃO ✅\n\n"
            f"Equipamento: {EQUIPAMENTO}\n"
            f"Fim: {hora_str}\n"
            f"Problema: {ultimo['motivo']}\n"
            f"Ação: {acao_final}"
        )
        if comentario and comentario.strip():
            msg += f"\nObs: {comentario.strip()}"

        st.session_state.whats_link = montar_link_whats(msg)
        st.session_state.final_msg_title = "Liberação registrada com sucesso ✅"
        st.session_state.finalizado = True
        st.rerun()

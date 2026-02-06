import streamlit as st
import pandas as pd
from thefuzz import process, fuzz
import re
from fpdf import FPDF
import base64

# --- CONFIGURATION ---
st.set_page_config(page_title="Yatra Pro Manager", page_icon="🚆", layout="wide")

# --- LOGIN SYSTEM (NEW ADDITION) ---
# પાસવર્ડ અહીં બદલો (Change Password Here)
MY_PASSWORD = "harekrishna"

if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

def check_login():
    st.title("🔐 Yatra Manager Login")
    password = st.text_input("Enter Password to Access", type="password")
    if st.button("Login"):
        if password == MY_PASSWORD:
            st.session_state["logged_in"] = True
            st.rerun()
        else:
            st.error("❌ ખોટો પાસવર્ડ! (Wrong Password)")

# જો લોગઈન ના હોય, તો ખાલી લોગઈન પેજ બતાવો
if not st.session_state["logged_in"]:
    check_login()
    st.stop()  # Stop execution here

# --- MAIN APP (ONLY SHOWS AFTER LOGIN) ---
st.sidebar.success("✅ Logged In Successfully")
if st.sidebar.button("Logout"):
    st.session_state["logged_in"] = False
    st.rerun()

st.title("🚆 Yatra Pro Manager (Secure Mode)")
st.markdown("### AI Matching + Risk Analysis + PDF Report")

# --- 1. FUNCTIONS ---

def calculate_risk(status_text):
    status_text = str(status_text).upper().strip()
    numbers = re.findall(r'\d+', status_text)
    wl_num = int(numbers[0]) if numbers else 0
    
    if "CNF" in status_text: return "Confirmed", "green"
    elif "RAC" in status_text: return "RAC (Safe)", "lightgreen"
    elif "RLWL" in status_text or "PQWL" in status_text:
        if wl_num > 10: return "High Risk (Quota)", "red"
        return "Medium Risk", "orange"
    elif "WL" in status_text:
        if wl_num > 25: return "High Risk (GNWL)", "red"
        return "Waiting", "yellow"
    return status_text, "grey"

class PDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 14)
        self.cell(0, 10, 'Yatra Smart Report', 0, 1, 'C')
        self.ln(5)
    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

def create_download_pdf(dataframe):
    pdf = PDF()
    pdf.add_page()
    pdf.set_font("Arial", size=9)
    pdf.set_fill_color(220, 220, 220)
    pdf.cell(30, 8, "PNR", 1, 0, 'C', 1)
    pdf.cell(50, 8, "Ticket Name", 1, 0, 'C', 1)
    pdf.cell(40, 8, "Match Status", 1, 0, 'C', 1)
    pdf.cell(40, 8, "Risk / Status", 1, 0, 'C', 1)
    pdf.cell(30, 8, "Route", 1, 1, 'C', 1)

    for index, row in dataframe.iterrows():
        pnr = str(row['PNR'])
        name = str(row['Ticket Name'])[:20]
        match_st = str(row['Match Status']).replace("✅", "OK:").replace("❌", "EXTRA:")
        risk_st = str(row['Risk Analysis'])
        route = str(row['Route'])
        
        if "High Risk" in risk_st: pdf.set_text_color(255, 0, 0)
        elif "OK" in match_st: pdf.set_text_color(0, 100, 0)
        else: pdf.set_text_color(0, 0, 0)
            
        pdf.cell(30, 8, pnr, 1)
        pdf.cell(50, 8, name, 1)
        pdf.cell(40, 8, match_st, 1)
        pdf.cell(40, 8, risk_st, 1)
        pdf.cell(30, 8, route, 1, 1)
        pdf.set_text_color(0, 0, 0)
    return pdf.output(dest='S').encode('latin-1', 'ignore')

# --- 2. MAIN UI ---
c1, c2 = st.columns(2)
dev_file = c1.file_uploader("Upload Devotees List (CSV)", type=["csv"])
pnr_file = c2.file_uploader("Upload PNR Data (CSV)", type=["csv"])

if dev_file and pnr_file:
    try:
        df_dev = pd.read_csv(dev_file)
        df_pnr = pd.read_csv(pnr_file)
        devotee_names = df_dev['Full_Name'].tolist()
        results = []
        
        for index, row in df_pnr.iterrows():
            ticket_name = str(row['Ticket_Name'])
            match_name, score = process.extractOne(ticket_name, devotee_names, scorer=fuzz.token_sort_ratio)
            
            if score >= 80: match_status, final_devotee = "✅ Matched", match_name
            else: match_status, final_devotee = "❌ Extra/Vacant", "Unknown"
            
            status_val = row['Current_Status']
            risk_msg, risk_color = calculate_risk(status_val)
            route_txt = f"{row['Source_Code']}->{row['Dest_Code']}"
            
            results.append({
                "PNR": row['PNR_Number'], "Ticket Name": ticket_name,
                "Matched Devotee": final_devotee, "Match Status": match_status,
                "Ticket Status": status_val, "Risk Analysis": risk_msg, "Route": route_txt
            })
            
        df_res = pd.DataFrame(results)
        
        st.divider()
        st.subheader("⚠️ Alerts & Analysis")
        high_risk = df_res[df_res['Risk Analysis'].str.contains("High Risk")]
        if not high_risk.empty: st.error(f"🚨 {len(high_risk)} Tickets are HIGH RISK!")
        else: st.success("✅ No High Risk Tickets found.")
            
        st.divider()
        st.subheader("📋 Full Details Table")
        st.dataframe(df_res)
        
        st.divider()
        st.subheader("📥 Download Reports")
        d1, d2 = st.columns(2)
        csv_data = df_res.to_csv(index=False).encode('utf-8')
        with d1: st.download_button("📥 Download Excel (CSV)", csv_data, "Yatra_Final.csv", "text/csv")
        with d2:
            if st.button("📄 Generate PDF Report"):
                try:
                    pdf_bytes = create_download_pdf(df_res)
                    b64 = base64.b64encode(pdf_bytes).decode()
                    href = f'<a href="data:application/octet-stream;base64,{b64}" download="Yatra_Report.pdf">Click here to Download PDF</a>'
                    st.markdown(href, unsafe_allow_html=True)
                    st.success("PDF Generated!")
                except Exception as e: st.error(f"PDF Error: {e}")
                    
    except Exception as e: st.error(f"Error: {e}")
else: st.info("Please upload both CSV files to start.")
import streamlit as st
import pandas as pd
from streamlit_gsheets import GSheetsConnection
from prophet import Prophet
from datetime import datetime
import plotly.express as px # New library for Pie Charts

# --- PAGE CONFIG ---
st.set_page_config(page_title="⚡ Energy AI", layout="centered")
st.title("⚡ Personal Energy Budget AI")

# Create Tabs
tab1, tab2 = st.tabs(["📊 Tracker & Forecast", "🔌 Appliance Split"])

# --- TAB 1: YOUR EXISTING TRACKER ---
with tab1:
    conn = st.connection("gsheets", type=GSheetsConnection)

    try:
        data = conn.read(worksheet="Logs", ttl=0)
        data['Date'] = pd.to_datetime(data['Date'])
    except Exception:
        data = pd.DataFrame(columns=["Date", "Meter_Reading", "Daily_Usage"])

    # INPUT FORM
    with st.expander("📝 Log New Reading", expanded=True):
        with st.form("entry_form"):
            reading = st.number_input("Current Meter Reading (kWh):", min_value=0.0, format="%.2f")
            submit = st.form_submit_button("Save Log")

            if submit:
                # Add time to prevent duplicates
                today = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                
                if not data.empty:
                    last_reading = data.iloc[-1]['Meter_Reading']
                    usage = reading - last_reading
                    if usage < 0: usage = 0 
                else:
                    usage = 0

                if usage >= 0:
                    new_row = pd.DataFrame([{"Date": today, "Meter_Reading": reading, "Daily_Usage": usage}])
                    updated_df = pd.concat([data, new_row], ignore_index=True)
                    conn.update(worksheet="Logs", data=updated_df)
                    st.success(f"✅ Saved! Usage: {usage:.2f} kWh")
                    st.rerun()

    # AI PREDICTION
    if len(data) >= 5:
        st.divider()
        st.subheader("🔮 AI Bill Forecast")
        
        df_train = data[['Date', 'Daily_Usage']].rename(columns={'Date': 'ds', 'Daily_Usage': 'y'})
        m = Prophet()
        m.fit(df_train)
        
        future = m.make_future_dataframe(periods=30)
        forecast = m.predict(future)
        
        st.line_chart(forecast.set_index('ds')[['yhat', 'trend']])
        
        predicted_units = forecast.tail(30)['yhat'].sum()
        bill = predicted_units * 8 
        st.metric(label="📉 Projected Bill (Next 30 Days)", value=f"₹{bill:.2f}")
    
    st.write("### History")
    st.dataframe(data.sort_values(by="Date", ascending=False), use_container_width=True)

# --- TAB 2: THE NEW APPLIANCE SPLITTER ---
with tab2:
    st.header("💡 Where is my money going?")
    st.write("Estimate your daily appliance usage to see the breakdown.")

    # 1. Define Standard Wattages (in kW)
    appliances = {
        "AC (1.5 Ton)": 1.5,
        "Geyser/Heater": 2.0,
        "Refrigerator": 0.15, # Average over 24h
        "Washing Machine": 0.5,
        "Microwave": 1.2,
        "Fans & Lights": 0.2,
        "Gaming PC / Laptop": 0.3
    }

    # 2. Create Sliders for User Input
    usage_breakdown = {}
    total_estimated_units = 0

    col1, col2 = st.columns(2)
    
    for i, (appliance, kw) in enumerate(appliances.items()):
        # Alternating columns for better layout
        with col1 if i % 2 == 0 else col2:
            hours = st.slider(f"{appliance} (Hours/Day)", 0, 24, 0, key=appliance)
            if hours > 0:
                units = kw * hours
                usage_breakdown[appliance] = units
                total_estimated_units += units

    st.divider()

    # 3. Calculate & Visualize
    if total_estimated_units > 0:
        # Convert to DataFrame for Plotly
        df_split = pd.DataFrame(list(usage_breakdown.items()), columns=['Appliance', 'Units'])
        
        # Calculate Cost (assuming ₹8/unit)
        df_split['Cost (₹)'] = df_split['Units'] * 8
        total_cost = total_estimated_units * 8

        # Show Metrics
        st.metric("Estimated Daily Cost", f"₹{total_cost:.2f}", f"{total_estimated_units:.2f} Units")

        # PIE CHART
        fig = px.pie(df_split, values='Units', names='Appliance', title='Daily Energy Split', hole=0.4)
        st.plotly_chart(fig)

        # Comparison Logic
        if not data.empty:
            actual_avg = data['Daily_Usage'].mean()
            diff = actual_avg - total_estimated_units
            
            if diff > 2:
                st.warning(f"⚠️ Gap Detected: You are using **{actual_avg:.2f} units** on average, but only accounted for **{total_estimated_units:.2f}**. You have 'Phantom Load' (maybe an old fridge or hidden device) consuming ~₹{diff*8:.0f}/day!")
            elif diff < -2:
                st.info(f"🤔 You overestimated! Your actual average is only **{actual_avg:.2f} units**.")
            else:
                st.success("✅ Accurate! Your profile matches your actual bill perfectly.")

    else:
        st.info("Adjust the sliders above to see your bill breakdown!")
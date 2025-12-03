import streamlit as st
import pandas as pd
from snowflake.snowpark.context import get_active_session
import re

# Get Snowflake session from Streamlit runtime
session = get_active_session()

st.title("Customer Orders Dashboard")

# --- Utility function ---
def load_data():
    query = "SELECT * FROM CUSTOMER_ORDERS_VIEW ORDER BY ORDER_DATE DESC"
    return session.sql(query).to_pandas()

df = load_data()

# --- Search / Filter UI ---
st.subheader("Filter Orders")

with st.expander("Filters"):
    search_term = st.text_input("Search by Customer or Product")
    min_qty = st.number_input("Minimum Quantity", min_value=0, value=0)
    city_filter = st.text_input("Filter by City")

filtered_df = df.copy()

if search_term:
    filtered_df = filtered_df[
        filtered_df.apply(lambda row: row.astype(str).str.contains(search_term, case=False).any(), axis=1)
    ]

if min_qty > 0:
    filtered_df = filtered_df[filtered_df["QUANTITY"] >= min_qty]

if city_filter:
    filtered_df = filtered_df[filtered_df["CITY"].str.contains(city_filter, case=False, na=False)]

st.dataframe(filtered_df, use_container_width=True)

# --- KPI Metrics ---
st.divider()
st.subheader("Overview")

col1, col2, col3 = st.columns(3)
col1.metric("Total Customers", df["CUSTOMER_ID"].nunique())
col2.metric("Total Orders", len(df))
col3.metric("Products Ordered", df['QUANTITY'].sum())

# --- Add/Edit/Delete Logic ---
st.divider()
st.subheader("Manage Data")

action = st.radio("Choose Action", ["Add Customer", "Add Order", "Edit Order", "Delete Order"])

def validation(action, **kwargs):
    errors = []

    if action == "Add Customer":

        full = kwargs.get("full", "")
        email = kwargs.get("email", "")
        phone = kwargs.get("phone", "")
        city = kwargs.get("city", "")
    
        if not full.strip():
            errors.append("Full Name is required")
    
        if not email:
            errors.append("Email is required.")
        
        elif not re.match(r"[^@]+@[^@]+\.[^@]+", email):
            errors.append("Invalid email format.")
    
        if not phone:
            errors.append("Phone number is required.")
        
        elif not re.match(r"^[0-9]{10}$", phone):
            errors.append("Phone must be exactly 10 digits.")
        
        if not city.strip():
            errors.append("City is required.")

    elif action == "Add Order":
        prod = kwargs.get("prod", "")

        if not prod.strip():
            errors.append("Product Name is required.")
            
        elif not re.match(r"^[A-Za-z0-9\s\-]{2,50}$", prod):
            errors.append("Product name must be 2–50 chars (letters, numbers, spaces or hyphens).")
    
    return errors

# 1. Add Customer
if action == "Add Customer":
    with st.form("add_customer"):
        full = st.text_input("Full Name")
        email = st.text_input("Email")
        phone = st.text_input("Phone")
        city = st.text_input("City")
        submit = st.form_submit_button("Add")

        if submit:
            customer_data = {
                "full": full,
                "email": email,
                "phone": phone,
                "city": city
            }
            errors = validation("Add Customer", **customer_data)
            if errors:
                for err in errors:
                    st.error(err)
            else:        
                session.sql(f"""
                    INSERT INTO CUSTOMERS (FULL_NAME, EMAIL, PHONE, CITY)
                    VALUES ('{full}', '{email}', '{phone}', '{city}');
                """).collect()
                st.success("Customer added!")
                st.rerun()

# 2. Add Order
elif action == "Add Order":
    customers = session.sql("SELECT CUSTOMER_ID, FULL_NAME FROM CUSTOMERS").to_pandas()
    with st.form("order_form"):
        selected = st.selectbox("Customer", customers["CUSTOMER_ID"].astype(str) + " - " + customers["FULL_NAME"])
        prod = st.text_input("Product Name")
        qty = st.number_input("Quantity", min_value=1)
        submit = st.form_submit_button("Submit")
        if submit:
            order_data = {
                "prod": prod
            }
            errors = validation("Add Order", **order_data)
            if errors:
                for err in errors:
                    st.error(err)
            else:
                cust_id = selected.split(" - ")[0]
                session.sql(f"""
                    INSERT INTO ORDERS (CUSTOMER_ID, PRODUCT_NAME, QUANTITY)
                    VALUES ({cust_id}, '{prod}', {qty});
                """).collect()
                st.success("Order added!")
                st.rerun()

# 3. Edit Order
elif action == "Edit Order":
    order_ids = df["ORDER_ID"].unique()
    selected_order = st.selectbox("Select Order", order_ids)

    order_row = df[df["ORDER_ID"] == selected_order].iloc[0]

    new_qty = st.number_input("Update Quantity", min_value=1, value=int(order_row["QUANTITY"]))
    new_prod = st.text_input("Update Product Name", value=order_row["PRODUCT_NAME"])
    
    if st.button("Save Changes"):
        session.sql(f"""
            UPDATE ORDERS 
            SET PRODUCT_NAME = '{new_prod}', QUANTITY = {new_qty}
            WHERE ORDER_ID = {selected_order};
        """).collect()
        st.success("Order updated successfully!")
        st.rerun()

# 4. Delete Order
elif action == "Delete Order":
    to_delete = st.selectbox("Select Order to Delete", df["ORDER_ID"].unique())

    if st.button("Delete Order"):
        session.sql(f"DELETE FROM ORDERS WHERE ORDER_ID = {to_delete};").collect()
        st.warning("Order deleted!")
        st.rerun()


st.divider()
st.caption("Built by Rajat, using Snowflake + Streamlit")

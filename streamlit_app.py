"""Streamlit frontend for payment operations."""
import streamlit as st
import requests
import json
from config import Config

# Page configuration
st.set_page_config(
    page_title="Authorize.Net Payment Integration",
    page_icon="💳",
    layout="wide"
)

# API base URL (configurable via environment variable for Docker)
import os
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

# Initialize session state
if "transaction_history" not in st.session_state:
    st.session_state.transaction_history = []
if "subscription_history" not in st.session_state:
    st.session_state.subscription_history = []


def make_api_request(endpoint: str, data: dict, method: str = "POST") -> dict:
    """Make API request to FastAPI backend."""
    try:
        if method == "POST":
            response = requests.post(f"{API_BASE_URL}{endpoint}", json=data, timeout=30)
        elif method == "GET":
            response = requests.get(f"{API_BASE_URL}{endpoint}", timeout=30)
        elif method == "PUT":
            response = requests.put(f"{API_BASE_URL}{endpoint}", json=data, timeout=30)
        else:
            return {"error": f"Unsupported HTTP method: {method}"}
        
        # Check if response is successful
        if response.status_code >= 400:
            # Try to parse error response
            try:
                error_data = response.json()
                # FastAPI wraps HTTPException details in a "detail" field
                detail = error_data.get("detail", error_data)
                
                # Handle different detail formats
                if isinstance(detail, dict):
                    # If detail is a dict, try to get error message
                    error_msg = detail.get("error") or detail.get("message")
                    if not error_msg:
                        # If no error key, try to format the whole dict nicely
                        error_parts = []
                        if detail.get("error_type"):
                            error_parts.append(f"[{detail.get('error_type')}]")
                        if detail.get("error"):
                            error_parts.append(detail.get("error"))
                        elif detail.get("message"):
                            error_parts.append(detail.get("message"))
                        else:
                            # Format all detail fields
                            error_parts.append(json.dumps(detail, indent=2))
                        error_msg = " ".join(error_parts) if error_parts else str(detail)
                else:
                    # If detail is a string or other type, use it directly
                    error_msg = str(detail)
                
                if not error_msg or error_msg == "{}" or error_msg.strip() == "":
                    error_msg = f"HTTP {response.status_code}: {response.text[:200]}"
                
                return {"error": error_msg}
            except (ValueError, json.JSONDecodeError):
                # If response is not JSON, return raw text
                return {"error": f"HTTP {response.status_code}: {response.text[:200] or 'Unknown error'}"}
        
        # Parse successful response
        try:
            return response.json()
        except (ValueError, json.JSONDecodeError) as e:
            return {"error": f"Invalid JSON response: {str(e)}", "response_text": response.text[:200]}
            
    except requests.exceptions.ConnectionError:
        return {"error": "Cannot connect to API. Make sure the FastAPI server is running on port 8000."}
    except requests.exceptions.Timeout:
        return {"error": "Request timed out. Please try again."}
    except Exception as e:
        return {"error": str(e)}


def main():
    """Main Streamlit application."""
    st.title("💳 Authorize.Net Payment Integration")
    st.markdown("---")
    
    # Sidebar for navigation
    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Select Operation",
        [
            "Purchase", 
            "Authorize", 
            "Capture", 
            "Refund", 
            "Void", 
            "Subscriptions",
            "Create Subscription",
            "Manage Subscription",
            "Transaction History"
        ]
    )
    
    st.sidebar.markdown("---")
    st.sidebar.info(
        f"**API Status:** {API_BASE_URL}\n\n"
        "Make sure the FastAPI server is running."
    )
    
    # Purchase Page
    if page == "Purchase":
        st.header("Purchase Transaction")
        st.markdown("Process a purchase (authorize and capture in one step)")
        
        col1, col2 = st.columns(2)
        
        with col1:
            amount = st.number_input("Amount", min_value=0.01, step=0.01, format="%.2f")
            card_number = st.text_input("Card Number", placeholder="4111111111111111")
            exp_date = st.text_input("Expiration Date", placeholder="MMYY or YYYY-MM (e.g., 1225 or 2025-12)")
        
        with col2:
            card_code = st.text_input("CVV/Card Code", placeholder="Optional")
            
            st.markdown("### Test Card Numbers (Sandbox)")
            st.info(
                "**Visa:** 4111111111111111\n\n"
                "**Mastercard:** 5424000000000015\n\n"
                "**Amex:** 370000000000002\n\n"
                "**Exp Date:** Any future date (e.g., 1225)\n\n"
                "**CVV:** Any 3-4 digits"
            )
        
        if st.button("Process Purchase", type="primary", use_container_width=True):
            if amount and card_number and exp_date:
                with st.spinner("Processing purchase..."):
                    result = make_api_request("/purchase", {
                        "amount": amount,
                        "card_number": card_number,
                        "exp_date": exp_date,
                        "card_code": card_code if card_code else None
                    })
                    
                    if "error" in result:
                        st.error(f"Error: {result['error']}")
                    elif result.get("status") == "success":
                        data = result.get("data", {})
                        st.success("✅ Purchase successful!")
                        st.json(data)
                        
                        # Add to transaction history
                        st.session_state.transaction_history.insert(0, {
                            "type": "Purchase",
                            "transaction_id": data.get("transaction_id"),
                            "amount": amount,
                            "status": "success",
                            "data": data
                        })
                    else:
                        st.error(f"Transaction failed: {result.get('detail', result)}")
            else:
                st.warning("Please fill in all required fields (Amount, Card Number, Expiration Date)")
    
    # Authorize Page
    elif page == "Authorize":
        st.header("Authorize Transaction")
        st.markdown("Authorize a transaction (capture separately using the Capture page)")
        
        col1, col2 = st.columns(2)
        
        with col1:
            amount = st.number_input("Amount", min_value=0.01, step=0.01, format="%.2f", key="auth_amount")
            card_number = st.text_input("Card Number", placeholder="4111111111111111", key="auth_card")
            exp_date = st.text_input("Expiration Date", placeholder="MMYY or YYYY-MM", key="auth_exp")
        
        with col2:
            card_code = st.text_input("CVV/Card Code", placeholder="Optional", key="auth_cvv")
            
            st.markdown("### About Authorization")
            st.info(
                "Authorization reserves funds but doesn't charge the card.\n\n"
                "Use the **Capture** page to complete the transaction after authorization."
            )
        
        if st.button("Authorize", type="primary", use_container_width=True):
            if amount and card_number and exp_date:
                with st.spinner("Processing authorization..."):
                    result = make_api_request("/authorize", {
                        "amount": amount,
                        "card_number": card_number,
                        "exp_date": exp_date,
                        "card_code": card_code if card_code else None
                    })
                    
                    if "error" in result:
                        st.error(f"Error: {result['error']}")
                    elif result.get("status") == "success":
                        data = result.get("data", {})
                        st.success("✅ Authorization successful!")
                        st.json(data)
                        
                        # Store Authorize.Net transaction ID in session state (required for capture)
                        # Use authnet_transaction_id if available, otherwise fall back to transaction_id
                        authnet_trans_id = data.get("authnet_transaction_id") or data.get("transaction_id")
                        st.session_state.last_auth_transaction_id = authnet_trans_id
                        
                        # Add to transaction history
                        st.session_state.transaction_history.insert(0, {
                            "type": "Authorize",
                            "transaction_id": data.get("transaction_id"),
                            "authnet_transaction_id": data.get("authnet_transaction_id"),
                            "amount": amount,
                            "status": "success",
                            "data": data
                        })
                        
                        # Show both IDs for clarity
                        if data.get("authnet_transaction_id"):
                            st.info(f"💡 Use Transaction ID **{data.get('authnet_transaction_id')}** on the Capture page")
                        else:
                            st.warning(f"⚠️ No Authorize.Net transaction ID returned. Using: **{data.get('transaction_id')}**")
                    else:
                        st.error(f"Authorization failed: {result.get('detail', result)}")
            else:
                st.warning("Please fill in all required fields")
    
    # Capture Page
    elif page == "Capture":
        st.header("Capture Transaction")
        st.markdown("Capture a previously authorized transaction")
        
        col1, col2 = st.columns(2)
        
        with col1:
            transaction_id = st.text_input(
                "Transaction ID", 
                placeholder="From authorization response",
                value=st.session_state.get("last_auth_transaction_id", "")
            )
            amount = st.number_input(
                "Amount (Optional)", 
                min_value=0.01, 
                step=0.01, 
                format="%.2f",
                key="capture_amount",
                help="Leave empty to capture full authorized amount"
            )
        
        with col2:
            st.markdown("### About Capture")
            st.info(
                "Capture charges the card for a previously authorized transaction.\n\n"
                "Use the Transaction ID from the authorization response.\n\n"
                "If amount is left empty, the full authorized amount will be captured."
            )
        
        if st.button("Capture", type="primary", use_container_width=True):
            if transaction_id:
                with st.spinner("Processing capture..."):
                    result = make_api_request("/capture", {
                        "transaction_id": transaction_id,
                        "amount": amount if amount > 0 else None
                    })
                    
                    if "error" in result:
                        st.error(f"Error: {result['error']}")
                    elif result.get("status") == "success":
                        data = result.get("data", {})
                        st.success("✅ Capture successful!")
                        st.json(data)
                        
                        # Add to transaction history
                        st.session_state.transaction_history.insert(0, {
                            "type": "Capture",
                            "transaction_id": data.get("transaction_id"),
                            "original_transaction_id": transaction_id,
                            "amount": amount if amount > 0 else "Full",
                            "status": "success",
                            "data": data
                        })
                    else:
                        st.error(f"Capture failed: {result.get('detail', result)}")
            else:
                st.warning("Please provide a Transaction ID")
    
    # Refund Page
    elif page == "Refund":
        st.header("Refund Transaction")
        st.markdown("Refund a previously captured transaction")
        
        col1, col2 = st.columns(2)
        
        with col1:
            transaction_id = st.text_input("Original Transaction ID", placeholder="From purchase/capture response")
            amount = st.number_input("Refund Amount", min_value=0.01, step=0.01, format="%.2f", key="refund_amount")
            card_number = st.text_input("Card Number (Last 4 digits may work)", placeholder="4111111111111111", key="refund_card")
        
        with col2:
            exp_date = st.text_input("Expiration Date (Optional)", placeholder="MMYY or YYYY-MM", key="refund_exp")
            
            st.markdown("### About Refunds")
            st.info(
                "Refund returns funds to the customer's card.\n\n"
                "Use the Transaction ID from the original purchase or capture.\n\n"
                "Card number may only need last 4 digits for refunds."
            )
        
        if st.button("Process Refund", type="primary", use_container_width=True):
            if transaction_id and amount and card_number:
                with st.spinner("Processing refund..."):
                    result = make_api_request("/refund", {
                        "transaction_id": transaction_id,
                        "amount": amount,
                        "card_number": card_number,
                        "exp_date": exp_date if exp_date else None
                    })
                    
                    if "error" in result:
                        st.error(f"Error: {result['error']}")
                    elif result.get("status") == "success":
                        data = result.get("data", {})
                        st.success("✅ Refund successful!")
                        st.json(data)
                        
                        # Add to transaction history
                        st.session_state.transaction_history.insert(0, {
                            "type": "Refund",
                            "transaction_id": data.get("transaction_id"),
                            "original_transaction_id": transaction_id,
                            "amount": amount,
                            "status": "success",
                            "data": data
                        })
                    else:
                        st.error(f"Refund failed: {result.get('detail', result)}")
            else:
                st.warning("Please fill in Transaction ID, Amount, and Card Number")
    
    # Void Page
    elif page == "Void":
        st.header("Void/Cancel Transaction")
        st.markdown("Void a transaction (must be done same day, before settlement)")
        
        col1, col2 = st.columns(2)
        
        with col1:
            transaction_id = st.text_input("Transaction ID to Void", placeholder="From previous transaction")
        
        with col2:
            st.markdown("### About Void")
            st.warning(
                "⚠️ Voids must be processed on the same day as the original transaction, before settlement.\n\n"
                "After settlement, use **Refund** instead of Void."
            )
        
        if st.button("Void Transaction", type="primary", use_container_width=True):
            if transaction_id:
                with st.spinner("Processing void..."):
                    result = make_api_request("/void", {
                        "transaction_id": transaction_id
                    })
                    
                    if "error" in result:
                        st.error(f"Error: {result['error']}")
                    elif result.get("status") == "success":
                        data = result.get("data", {})
                        st.success("✅ Void successful!")
                        st.json(data)
                        
                        # Add to transaction history
                        st.session_state.transaction_history.insert(0, {
                            "type": "Void",
                            "transaction_id": data.get("transaction_id"),
                            "original_transaction_id": transaction_id,
                            "status": "success",
                            "data": data
                        })
                    else:
                        st.error(f"Void failed: {result.get('detail', result)}")
            else:
                st.warning("Please provide a Transaction ID")
    
    # Create Subscription Page
    elif page == "Create Subscription":
        st.header("🔄 Create Subscription")
        st.markdown("Set up a recurring billing subscription")
        
        col1, col2 = st.columns(2)
        
        with col1:
            plan_name = st.text_input("Plan Name", placeholder="Monthly Premium Plan", value="Monthly Plan")
            amount = st.number_input("Amount", min_value=0.01, step=0.01, format="%.2f", key="sub_amount")
            interval = st.selectbox(
                "Billing Interval",
                ["monthly", "yearly", "weekly", "daily"],
                index=0,
                key="sub_interval"
            )
            card_number = st.text_input("Card Number", placeholder="4111111111111111", key="sub_card")
            exp_date = st.text_input("Expiration Date", placeholder="MMYY or YYYY-MM", key="sub_exp")
        
        with col2:
            card_code = st.text_input("CVV/Card Code", placeholder="Optional", key="sub_cvv")
            start_date = st.date_input(
                "Start Date (Optional)", 
                value=None,
                help="Leave empty to start today"
            )
            trial_days = st.number_input("Trial Days (Optional)", min_value=0, value=0, step=1, key="sub_trial")
            customer_email = st.text_input("Customer Email (Optional)", placeholder="customer@example.com", key="sub_email")
            customer_first_name = st.text_input("Customer First Name (Optional)", key="sub_first")
            customer_last_name = st.text_input("Customer Last Name (Optional)", key="sub_last")
            
            st.markdown("### About Subscriptions")
            st.info(
                "Subscriptions automatically charge the card at regular intervals.\n\n"
                "Authorize.Net handles all recurring billing automatically.\n\n"
                "Use the **Manage Subscription** page to update or cancel."
            )
        
        if st.button("Create Subscription", type="primary", use_container_width=True):
            if plan_name and amount and card_number and exp_date:
                with st.spinner("Creating subscription..."):
                    subscription_data = {
                        "plan_name": plan_name,
                        "amount": amount,
                        "interval": interval,
                        "card_number": card_number,
                        "exp_date": exp_date,
                        "card_code": card_code if card_code else None,
                        "start_date": start_date.isoformat() if start_date else None,
                        "trial_days": trial_days if trial_days > 0 else None,
                        "customer_email": customer_email if customer_email else None,
                        "customer_first_name": customer_first_name if customer_first_name else None,
                        "customer_last_name": customer_last_name if customer_last_name else None
                    }
                    # Remove None values
                    subscription_data = {k: v for k, v in subscription_data.items() if v is not None}
                    
                    result = make_api_request("/subscriptions", subscription_data, method="POST")
                    
                    if "error" in result:
                        st.error(f"Error: {result['error']}")
                    elif result.get("status") == "success":
                        data = result.get("data", {})
                        st.success("✅ Subscription created successfully!")
                        st.json(data)
                        
                        # Add to subscription history
                        st.session_state.subscription_history.insert(0, {
                            "type": "Subscription Created",
                            "subscription_id": data.get("subscription_id"),
                            "plan_name": plan_name,
                            "amount": amount,
                            "interval": interval,
                            "status": data.get("status", "active"),
                            "data": data
                        })
                        
                        # Store subscription ID for easy access
                        if data.get("subscription_id"):
                            st.info(f"💡 Subscription ID: **{data.get('subscription_id')}**")
                            st.info(f"📅 Next billing date: **{data.get('next_billing_date', 'N/A')}**")
                    else:
                        st.error(f"Subscription creation failed: {result.get('detail', result)}")
            else:
                st.warning("Please fill in all required fields (Plan Name, Amount, Card Number, Expiration Date)")
    
    # Manage Subscription Page
    elif page == "Manage Subscription":
        st.header("⚙️ Manage Subscription")
        
        tab1, tab2, tab3, tab4 = st.tabs(["Get Subscription", "Update Subscription", "Cancel Subscription", "Subscription History"])
        
        with tab1:
            st.subheader("Get Subscription Details")
            subscription_id = st.text_input("Subscription ID", placeholder="Enter subscription ID", key="get_sub_id")
            
            if st.button("Get Subscription", type="primary"):
                if subscription_id:
                    with st.spinner("Fetching subscription details..."):
                        result = make_api_request(f"/subscriptions/{subscription_id}", {}, method="GET")
                        
                        if "error" in result:
                            st.error(f"Error: {result['error']}")
                        elif result.get("status") == "success":
                            data = result.get("data", {})
                            st.success("✅ Subscription details retrieved!")
                            st.json(data)
                        else:
                            st.error(f"Failed to get subscription: {result.get('detail', result)}")
                else:
                    st.warning("Please provide a Subscription ID")
        
        with tab2:
            st.subheader("Update Subscription")
            subscription_id = st.text_input("Subscription ID", placeholder="Enter subscription ID", key="update_sub_id")
            
            col1, col2 = st.columns(2)
            with col1:
                new_amount = st.number_input("New Amount (Optional)", min_value=0.01, step=0.01, format="%.2f", value=None, key="update_amount")
                new_interval = st.selectbox(
                    "New Interval (Optional)",
                    [None, "monthly", "yearly", "weekly", "daily"],
                    index=0,
                    key="update_interval"
                )
            with col2:
                new_billing_date = st.date_input("New Next Billing Date (Optional)", value=None, key="update_date")
            
            if st.button("Update Subscription", type="primary"):
                if subscription_id:
                    with st.spinner("Updating subscription..."):
                        update_data = {}
                        if new_amount:
                            update_data["amount"] = new_amount
                        if new_interval:
                            update_data["interval"] = new_interval
                        if new_billing_date:
                            update_data["next_billing_date"] = new_billing_date.isoformat()
                        
                        if update_data:
                            result = make_api_request(f"/subscriptions/{subscription_id}", update_data, method="PUT")
                            
                            if "error" in result:
                                st.error(f"Error: {result['error']}")
                            elif result.get("status") == "success":
                                data = result.get("data", {})
                                st.success("✅ Subscription updated successfully!")
                                st.json(data)
                            else:
                                st.error(f"Update failed: {result.get('detail', result)}")
                        else:
                            st.warning("Please provide at least one field to update")
                else:
                    st.warning("Please provide a Subscription ID")
        
        with tab3:
            st.subheader("Cancel Subscription")
            st.warning("⚠️ This action cannot be undone. The subscription will stop billing immediately.")
            subscription_id = st.text_input("Subscription ID", placeholder="Enter subscription ID", key="cancel_sub_id")
            
            if st.button("Cancel Subscription", type="primary"):
                if subscription_id:
                    with st.spinner("Canceling subscription..."):
                        result = make_api_request(f"/subscriptions/{subscription_id}/cancel", {}, method="POST")
                        
                        if "error" in result:
                            st.error(f"Error: {result['error']}")
                        elif result.get("status") == "success":
                            data = result.get("data", {})
                            st.success("✅ Subscription canceled successfully!")
                            st.json(data)
                            
                            # Update subscription history
                            for sub in st.session_state.subscription_history:
                                if sub.get("subscription_id") == subscription_id:
                                    sub["status"] = "canceled"
                                    break
                        else:
                            st.error(f"Cancel failed: {result.get('detail', result)}")
                else:
                    st.warning("Please provide a Subscription ID")
        
        with tab4:
            st.subheader("Subscription History")
            if st.session_state.subscription_history:
                st.info(f"Total subscriptions: {len(st.session_state.subscription_history)}")
                
                for idx, subscription in enumerate(st.session_state.subscription_history):
                    with st.expander(
                        f"{subscription['type']} - ID: {subscription.get('subscription_id', 'N/A')} - "
                        f"Plan: {subscription.get('plan_name', 'N/A')} - "
                        f"Amount: ${subscription.get('amount', 'N/A')} - "
                        f"Status: {subscription.get('status', 'N/A')}"
                    ):
                        st.json(subscription)
                
                if st.button("Clear Subscription History", type="secondary"):
                    st.session_state.subscription_history = []
                    st.rerun()
            else:
                st.info("No subscriptions yet. Create a subscription to see history here.")
    
    # Subscriptions Overview Page
    elif page == "Subscriptions":
        st.header("🔄 Subscriptions Overview")
        st.markdown("Manage your recurring billing subscriptions")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Total Subscriptions", len(st.session_state.subscription_history))
        
        with col2:
            active_subs = sum(1 for sub in st.session_state.subscription_history if sub.get("status") == "active")
            st.metric("Active Subscriptions", active_subs)
        
        with col3:
            st.metric("Quick Actions", "Create | Manage")
        
        st.markdown("---")
        
        st.info("💡 Use the navigation menu to:")
        st.markdown("""
        - **Create Subscription**: Set up a new recurring billing plan
        - **Manage Subscription**: Get, update, or cancel existing subscriptions
        """)
        
        if st.session_state.subscription_history:
            st.subheader("Recent Subscriptions")
            for subscription in st.session_state.subscription_history[:5]:  # Show last 5
                status_color = "🟢" if subscription.get("status") == "active" else "🔴"
                st.write(f"{status_color} **{subscription.get('plan_name', 'N/A')}** - "
                        f"ID: `{subscription.get('subscription_id', 'N/A')}` - "
                        f"${subscription.get('amount', 'N/A')} {subscription.get('interval', 'N/A')}")
    
    # Transaction History Page
    elif page == "Transaction History":
        st.header("Transaction History")
        
        if st.session_state.transaction_history:
            st.info(f"Total transactions: {len(st.session_state.transaction_history)}")
            
            for idx, transaction in enumerate(st.session_state.transaction_history):
                with st.expander(
                    f"{transaction['type']} - ID: {transaction.get('transaction_id', 'N/A')} - "
                    f"Amount: ${transaction.get('amount', 'N/A')} - "
                    f"Status: {transaction.get('status', 'N/A')}"
                ):
                    st.json(transaction)
            
            if st.button("Clear History", type="secondary"):
                st.session_state.transaction_history = []
                st.rerun()
        else:
            st.info("No transactions yet. Process a payment to see history here.")


if __name__ == "__main__":
    main()

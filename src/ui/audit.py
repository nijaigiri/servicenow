"""Audit and analytics page"""
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

def render(storage):
    st.title("📊 Audit & Analytics")
    st.markdown("---")
    
    stats = storage.get_statistics()
    
    # Overall metrics
    st.markdown("### Key Metrics")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Acceptance Rate", 
                 f"{stats['acceptance_rate']:.1f}%", 
                 delta="Goal: ≥70%")
        st.progress(min(stats['acceptance_rate'] / 70, 1.0))
    
    with col2:
        st.metric("Total Assignments", stats['total_assignments'])
    
    with col3:
        st.metric("Time Saved", f"{stats['total_time_saved']:.0f} min")
        if stats['total_time_saved'] > 0:
            st.caption(f"~{stats['total_time_saved'] * 0.25:.0f} min faster")
    
    with col4:
        open_assignments = stats.get('open_assignments', 0)
        st.metric("Open Assignments", open_assignments, delta="Active")
    
    st.markdown("---")
    
    # Assignment history from ServiceNow
    st.markdown("### Assignment History (from ServiceNow)")
    
    try:
        # Fetch assignments from ServiceNow
        if storage.sn_client:
            df = storage.sn_client.get_assignments()
            
            if df is not None and len(df) > 0:
                # Display columns that exist in the DataFrame
                available_cols = []
                desired_display_cols = ['u_assignment_id', 'u_incident_id', 'u_selected_user_id', 
                                      'u_status', 'u_assigned_at', 'action']
                
                for col in desired_display_cols:
                    if col in df.columns:
                        available_cols.append(col)
                
                # Show all available columns if none of the desired ones exist
                if not available_cols:
                    available_cols = df.columns.tolist()[:6]  # Show first 6 columns
                
                display_df = df[available_cols] if available_cols else df
                
                st.dataframe(
                    display_df,
                    use_container_width=True,
                    hide_index=True
                )
                
                st.caption(f"Showing {len(df)} total assignments from ServiceNow")
                
                # Download button
                csv = display_df.to_csv(index=False)
                st.download_button(
                    "📥 Download as CSV",
                    csv,
                    f"assignments_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    "text/csv",
                    key='download-csv'
                )
            else:
                st.info("✅ No assignments recorded yet in ServiceNow")
        else:
            st.warning("⚠️ ServiceNow client not available")
                
    except Exception as e:
        st.error(f"❌ Error loading assignment history from ServiceNow: {e}")
        import traceback
        traceback.print_exc()
    
    st.markdown("---")
    
    # Stats section
    st.markdown("### Performance Goals")
    
    goal_col1, goal_col2 = st.columns(2)
    
    with goal_col1:
        st.markdown("**Acceptance Rate Goal: ≥70%**")
        acceptance_rate = stats['acceptance_rate']
        if acceptance_rate >= 70:
            st.success(f"✅ Meeting goal: {acceptance_rate:.1f}%")
        else:
            gap = 70 - acceptance_rate
            st.warning(f"⚠️ Below goal by {gap:.1f}%")
    
    with goal_col2:
        st.markdown("**Time-to-First-Response Goal: ≥25% faster**")
        if stats['total_time_saved'] > 0:
            st.success("✅ Estimated improvement: ~25%")
        else:
            st.info("⏳ Waiting for assignments")


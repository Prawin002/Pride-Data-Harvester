import streamlit as st
import pandas as pd
from vessel_config import VesselConfigManager
from data_processor import ERPDataProcessor

# Initialize session state
if 'config_manager' not in st.session_state:
    st.session_state.config_manager = VesselConfigManager()
if 'data_processor' not in st.session_state:
    st.session_state.data_processor = ERPDataProcessor()

# Page configuration
st.set_page_config(
    page_title="Enhanced ERP Data Processor", 
    layout="wide",
    initial_sidebar_state="expanded"
)

def main_interface():
    """Main application interface"""
    st.title("Enhanced ERP Data Processor")
    st.markdown("Process ERP data with configurable vessel-specific column mappings")
    
    # Sidebar for navigation
    with st.sidebar:
        st.header("Navigation")
        page = st.radio("Select Page:", ["Data Processing", "Vessel Configuration"])
    
    if page == "Data Processing":
        data_processing_page()
    else:
        vessel_configuration_page()

def data_processing_page():
    """Main data processing interface"""
    st.header("Data Processing")
    
    # Get available vessel types
    vessel_types = st.session_state.config_manager.get_vessel_types()
    
    if not vessel_types:
        st.warning("No vessel types configured. Please add vessel types in the Configuration page.")
        return
    
    # Vessel selection
    col1, col2 = st.columns([1, 1])
    
    with col1:
        selected_vessel = st.selectbox("Select Vessel Type", vessel_types)
    
    with col2:
        # File uploader with error handling
        try:
            uploaded_file = st.file_uploader(
                "Upload Consumption.xlsx or .xls", 
                type=["xlsx", "xls"],
                help="Maximum file size: 200MB"
            )
        except Exception as e:
            st.error(f"File upload error: {e}")
            uploaded_file = None
    
    if uploaded_file and selected_vessel:
        # Read uploaded Excel file with enhanced error handling
        try:
            # Check file size
            if uploaded_file.size > 200 * 1024 * 1024:  # 200MB limit
                st.error("File size exceeds 200MB limit. Please upload a smaller file.")
                return
            
            # Reset file pointer to beginning
            uploaded_file.seek(0)
            
            # Determine engine based on file extension
            engine = 'openpyxl' if uploaded_file.name.endswith('.xlsx') else 'xlrd'
            
            # List available sheets
            excel_file = pd.ExcelFile(uploaded_file, engine=engine)
            sheet_names = excel_file.sheet_names
            
            # Sheet selection
            if len(sheet_names) == 1:
                selected_sheets = sheet_names
                st.info(f"Sheet: **{selected_sheets[0]}**")
            else:
                select_all = st.checkbox("Select All Sheets", value=False)
                if select_all:
                    selected_sheets = sheet_names
                    st.multiselect(
                        "Sheets to Process",
                        sheet_names,
                        default=sheet_names,
                        disabled=True,
                        help="All sheets selected"
                    )
                else:
                    selected_sheets = st.multiselect(
                        "Select Sheets to Process",
                        sheet_names,
                        default=[sheet_names[0]],
                        help="Choose one or more sheets to process. Each sheet will become a tab in the output file."
                    )
            
            if not selected_sheets:
                st.warning("Please select at least one sheet to process.")
                return
            
            # Read the first selected sheet to get column info for configuration
            uploaded_file.seek(0)
            first_sheet_df = pd.read_excel(uploaded_file, sheet_name=selected_sheets[0], engine=engine)
            
            # Validate first sheet
            if not st.session_state.data_processor.validate_data(first_sheet_df):
                return
            
            # Show data preview of first sheet
            with st.expander(f"📊 Data Preview ({selected_sheets[0]})", expanded=False):
                st.session_state.data_processor.preview_data(first_sheet_df)
            
            # Get vessel-specific columns (based on first sheet structure)
            vessel_columns = st.session_state.config_manager.get_vessel_columns(selected_vessel)
            uploaded_columns = list(first_sheet_df.columns)
            
            # Check for missing and unmapped columns
            missing_columns = st.session_state.config_manager.get_missing_columns(uploaded_columns, selected_vessel)
            unmapped_columns = st.session_state.config_manager.get_unmapped_columns(uploaded_columns, selected_vessel)
            
            # Display column analysis
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("Required Columns", len(vessel_columns))
            with col2:
                st.metric("Available Columns", len([col for col in vessel_columns if col in uploaded_columns]))
            with col3:
                st.metric("Unmapped Columns", len(unmapped_columns))
            
            # Show warnings for missing columns
            if missing_columns:
                st.warning(f"⚠️ Missing columns for {selected_vessel}: {', '.join(missing_columns)}")
            
            # Show unmapped columns with option to add them
            if unmapped_columns:
                with st.expander("🔍 Unmapped Columns Found", expanded=True):
                    st.info(f"Found {len(unmapped_columns)} columns not mapped for {selected_vessel}")
                    
                    additional_columns = st.multiselect(
                        "Select additional columns to include:",
                        unmapped_columns,
                        help="These columns will be added to the processed data but not saved to vessel configuration"
                    )
                    
                    if additional_columns:
                        if st.button("💾 Add selected columns to vessel configuration"):
                            current_columns = vessel_columns + additional_columns
                            if st.session_state.config_manager.update_vessel_columns(selected_vessel, current_columns):
                                st.success(f"Added {len(additional_columns)} columns to {selected_vessel} configuration")
                                st.rerun()
                            else:
                                st.error("Failed to update vessel configuration")
            else:
                additional_columns = []
            
            # Combine vessel columns with additional selected columns
            final_columns = vessel_columns + additional_columns
            available_final_columns = [col for col in final_columns if col in uploaded_columns]
            
            if not available_final_columns:
                st.error("No matching columns found between uploaded file and vessel configuration.")
                return
            
            # Process all selected sheets
            processed_sheets = {}
            for sheet in selected_sheets:
                uploaded_file.seek(0)
                sheet_df = pd.read_excel(uploaded_file, sheet_name=sheet, engine=engine)
                sheet_cols = [col for col in available_final_columns if col in sheet_df.columns]
                if sheet_cols:
                    processed_sheets[sheet] = st.session_state.data_processor.process_data(sheet_df, sheet_cols)
            
            if not processed_sheets:
                st.error("No data could be processed from the selected sheets.")
                return
            
            # Display processed data (show each sheet in a tab)
            st.subheader(f"Processed ERP Data for {selected_vessel}")
            
            if len(processed_sheets) == 1:
                sheet_name, sheet_data = next(iter(processed_sheets.items()))
                st.caption(f"Sheet: {sheet_name}")
                st.dataframe(sheet_data, use_container_width=True)
            else:
                preview_tabs = st.tabs(list(processed_sheets.keys()))
                for tab, (sheet_name, sheet_data) in zip(preview_tabs, processed_sheets.items()):
                    with tab:
                        st.dataframe(sheet_data, use_container_width=True)
            
            # Download section
            st.subheader("Download Processed Data")
            
            col1, col2 = st.columns([1, 1])
            
            with col1:
                excel_data, filename = st.session_state.data_processor.create_multi_sheet_excel_download(
                    processed_sheets, selected_vessel
                )
                if excel_data:
                    st.download_button(
                        label=f"📥 Download {selected_vessel} ERP File",
                        data=excel_data,
                        file_name=filename,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
            
            with col2:
                # For CSV, combine all sheets into one
                combined_df = pd.concat(
                    [df.assign(Sheet=name) for name, df in processed_sheets.items()],
                    ignore_index=True
                )
                csv_data = combined_df.to_csv(index=False)
                st.download_button(
                    label=f"📄 Download as CSV",
                    data=csv_data,
                    file_name=f"{selected_vessel}_ERP_Processed.csv",
                    mime="text/csv",
                    use_container_width=True
                )
        
        except Exception as e:
            st.error(f"Error reading Excel file: {e}")

def vessel_configuration_page():
    """Vessel configuration management interface"""
    st.header("Vessel Configuration Management")
    
    # Tabs for different configuration operations
    tab1, tab2, tab3 = st.tabs(["📋 View Configurations", "➕ Add Vessel Type", "✏️ Edit Configurations"])
    
    with tab1:
        view_configurations()
    
    with tab2:
        add_vessel_type()
    
    with tab3:
        edit_configurations()

def view_configurations():
    """Display current vessel configurations"""
    st.subheader("Current Vessel Configurations")
    
    vessel_types = st.session_state.config_manager.get_vessel_types()
    
    if not vessel_types:
        st.info("No vessel types configured yet.")
        return
    
    for vessel_type in vessel_types:
        with st.expander(f"🚢 {vessel_type}", expanded=False):
            columns = st.session_state.config_manager.get_vessel_columns(vessel_type)
            st.write(f"**Number of columns:** {len(columns)}")
            
            # Display columns in a nice format
            if columns:
                # Create columns display
                cols_per_row = 3
                for i in range(0, len(columns), cols_per_row):
                    cols = st.columns(cols_per_row)
                    for j, col in enumerate(columns[i:i+cols_per_row]):
                        cols[j].write(f"• {col}")
            else:
                st.write("No columns configured.")

def add_vessel_type():
    """Interface to add new vessel type"""
    st.subheader("Add New Vessel Type")
    
    # Form for adding new vessel type
    with st.form("add_vessel_form"):
        vessel_name = st.text_input("Vessel Type Name", placeholder="e.g., Panamax")
        
        st.write("**Column Configuration:**")
        columns_text = st.text_area(
            "Enter column names (one per line):",
            height=200,
            placeholder="Report Date\nVoyage Number\nUTC Date & Time\n..."
        )
        
        submit_button = st.form_submit_button("Add Vessel Type")
        
        if submit_button:
            if vessel_name and columns_text:
                # Parse columns from text area
                columns = [col.strip() for col in columns_text.split('\n') if col.strip()]
                
                if columns:
                    # Check if vessel type already exists
                    existing_types = st.session_state.config_manager.get_vessel_types()
                    if vessel_name in existing_types:
                        st.error(f"Vessel type '{vessel_name}' already exists.")
                    else:
                        # Add vessel type
                        if st.session_state.config_manager.add_vessel_type(vessel_name, columns):
                            st.success(f"Successfully added '{vessel_name}' with {len(columns)} columns.")
                            st.rerun()
                        else:
                            st.error("Failed to add vessel type.")
                else:
                    st.error("Please enter at least one column name.")
            else:
                st.error("Please enter both vessel name and column names.")

def edit_configurations():
    """Interface to edit existing configurations"""
    st.subheader("Edit Vessel Configurations")
    
    vessel_types = st.session_state.config_manager.get_vessel_types()
    
    if not vessel_types:
        st.info("No vessel types configured yet.")
        return
    
    selected_vessel = st.selectbox("Select vessel type to edit:", vessel_types)
    
    if selected_vessel:
        current_columns = st.session_state.config_manager.get_vessel_columns(selected_vessel)
        
        # Form for editing
        with st.form(f"edit_vessel_form_{selected_vessel}"):
            st.write(f"**Editing: {selected_vessel}**")
            
            # Display current columns as editable text area
            columns_text = '\n'.join(current_columns)
            new_columns_text = st.text_area(
                "Edit column names (one per line):",
                value=columns_text,
                height=200
            )
            
            col1, col2 = st.columns([1, 1])
            
            with col1:
                update_button = st.form_submit_button("Update Columns", type="primary")
            
            with col2:
                delete_button = st.form_submit_button("Delete Vessel Type", type="secondary")
            
            if update_button:
                # Parse new columns
                new_columns = [col.strip() for col in new_columns_text.split('\n') if col.strip()]
                
                if new_columns:
                    if st.session_state.config_manager.update_vessel_columns(selected_vessel, new_columns):
                        st.success(f"Successfully updated '{selected_vessel}' configuration.")
                        st.rerun()
                    else:
                        st.error("Failed to update vessel configuration.")
                else:
                    st.error("Please enter at least one column name.")
            
            if delete_button:
                # Confirmation for deletion
                if st.session_state.config_manager.delete_vessel_type(selected_vessel):
                    st.success(f"Successfully deleted '{selected_vessel}' configuration.")
                    st.rerun()
                else:
                    st.error("Failed to delete vessel configuration.")

if __name__ == "__main__":
    main_interface()

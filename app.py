import streamlit as st
import pandas as pd
import zipfile
from io import BytesIO
from vessel_config import VesselConfigManager
from data_processor import ERPDataProcessor

# Initialize session state
if 'config_manager' not in st.session_state:
    st.session_state.config_manager = VesselConfigManager()
if 'data_processor' not in st.session_state:
    st.session_state.data_processor = ERPDataProcessor()

# Page configuration
st.set_page_config(
    page_title="Pride Data Harvester", 
    layout="wide",
    initial_sidebar_state="expanded"
)

def main_interface():
    """Main application interface"""
    st.title("Pride Data Harvester")
    st.markdown("Process ERP data with configurable vessel-specific column mappings")
    
    # Sidebar for navigation
    with st.sidebar:
        st.header("Navigation")
        page = st.radio("Select Page:", ["Data Processing", "Excel Tools", "Vessel Configuration"])
    
    if page == "Data Processing":
        data_processing_page()
    elif page == "Excel Tools":
        excel_tools_page()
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
                "Upload a consumption file (.xlsx, .xls, or .csv)", 
                type=["xlsx", "xls", "csv"],
                help="Maximum file size: 200MB"
            )
        except Exception as e:
            st.error(f"File upload error: {e}")
            uploaded_file = None
    
    if uploaded_file and selected_vessel:
        # Read uploaded Excel or CSV file with enhanced error handling
        try:
            # Check file size
            if uploaded_file.size > 200 * 1024 * 1024:  # 200MB limit
                st.error("File size exceeds 200MB limit. Please upload a smaller file.")
                return
            
            # Reset file pointer to beginning
            uploaded_file.seek(0)

            is_csv = uploaded_file.name.lower().endswith(".csv")
            if is_csv:
                engine = None
                sheet_names = ["CSV Data"]
                selected_sheets = sheet_names
                st.info("Processing the uploaded CSV as a single data table.")
            else:
                # Determine engine based on file extension
                engine = 'openpyxl' if uploaded_file.name.lower().endswith('.xlsx') else 'xlrd'

                # List available workbook sheets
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
            if is_csv:
                first_sheet_df = pd.read_csv(uploaded_file, encoding="utf-8-sig")
            else:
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
                if is_csv:
                    sheet_df = pd.read_csv(uploaded_file, encoding="utf-8-sig")
                else:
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
            st.error(f"Error reading uploaded file: {e}")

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

def excel_tools_page():
    """Excel utility tools: merge workbooks and split workbooks"""
    st.header("Excel Tools")
    
    tab1, tab2 = st.tabs(["🔗 Merge Workbooks", "✂️ Split Workbook"])
    
    with tab1:
        merge_workbooks_tab()
    
    with tab2:
        split_workbook_tab()


def merge_workbooks_tab():
    """Upload multiple Excel workbooks and combine all sheets into one file"""
    st.subheader("Merge Multiple Workbooks into One")
    st.markdown("Upload two or more Excel files. Every sheet from each file will be combined into a single output workbook.")
    
    uploaded_files = st.file_uploader(
        "Upload Excel files to merge",
        type=["xlsx", "xls"],
        accept_multiple_files=True,
        help="Select two or more Excel files. Sheets with duplicate names will have a suffix added automatically."
    )
    
    if not uploaded_files:
        st.info("Upload at least two Excel files to get started.")
        return
    
    if len(uploaded_files) < 2:
        st.warning("Please upload at least two files to merge.")
        return
    
    st.success(f"{len(uploaded_files)} files ready to merge.")
    
    # Preview sheets from each file
    with st.expander("Preview sheet names per file", expanded=False):
        for f in uploaded_files:
            engine = 'openpyxl' if f.name.endswith('.xlsx') else 'xlrd'
            f.seek(0)
            xf = pd.ExcelFile(f, engine=engine)
            st.write(f"**{f.name}** — sheets: {', '.join(xf.sheet_names)}")
    
    output_name = st.text_input("Output file name", value="Merged_Workbook.xlsx")
    if not output_name.endswith('.xlsx'):
        output_name += '.xlsx'
    
    if st.button("Merge Files", type="primary"):
        output = BytesIO()
        seen_names = {}
        
        try:
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                for f in uploaded_files:
                    engine = 'openpyxl' if f.name.endswith('.xlsx') else 'xlrd'
                    f.seek(0)
                    xf = pd.ExcelFile(f, engine=engine)
                    
                    for sheet in xf.sheet_names:
                        base = sheet[:28]
                        if base in seen_names:
                            seen_names[base] += 1
                            safe_name = f"{base}_{seen_names[base]}"
                        else:
                            seen_names[base] = 0
                            safe_name = base
                        
                        f.seek(0)
                        df = pd.read_excel(f, sheet_name=sheet, engine=engine)
                        df.to_excel(writer, sheet_name=safe_name, index=False)
            
            st.download_button(
                label="📥 Download Merged Workbook",
                data=output.getvalue(),
                file_name=output_name,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
            st.success(f"Merged {sum(1 for f in uploaded_files for _ in pd.ExcelFile(f, engine='openpyxl' if f.name.endswith('.xlsx') else 'xlrd').sheet_names)} sheets into one workbook.")
        except Exception as e:
            st.error(f"Error merging files: {e}")


def split_workbook_tab():
    """Upload one multi-sheet workbook and split selected sheets into separate Excel files in a ZIP"""
    st.subheader("Split a Workbook into Separate Files")
    st.markdown(
        "Upload a multi-sheet Excel file. Choose which sheets (or a range) to extract. "
        "Each selected sheet is saved as its own Excel file, and everything is bundled into a single ZIP download."
    )
    
    uploaded_file = st.file_uploader(
        "Upload Excel workbook to split",
        type=["xlsx", "xls"],
        key="split_uploader",
        help="Upload the workbook you want to split."
    )
    
    if not uploaded_file:
        st.info("Upload an Excel workbook to get started.")
        return
    
    engine = 'openpyxl' if uploaded_file.name.endswith('.xlsx') else 'xlrd'
    uploaded_file.seek(0)
    xf = pd.ExcelFile(uploaded_file, engine=engine)
    sheet_names = xf.sheet_names
    
    if len(sheet_names) < 2:
        st.warning("This workbook only has one sheet — nothing to split.")
        return
    
    st.write(f"Found **{len(sheet_names)} sheets** in the workbook.")
    
    # Selection method
    selection_mode = st.radio(
        "Sheet selection method",
        ["Pick sheets individually", "Select by range"],
        horizontal=True
    )
    
    if selection_mode == "Pick sheets individually":
        select_all = st.checkbox("Select all sheets", value=False)
        if select_all:
            selected_sheets = sheet_names
            st.multiselect("Sheets to split", sheet_names, default=sheet_names, disabled=True)
        else:
            selected_sheets = st.multiselect(
                "Sheets to split",
                sheet_names,
                default=sheet_names[:2],
                help="Select the sheets you want to extract as individual files."
            )
    else:
        col1, col2 = st.columns(2)
        with col1:
            from_sheet = st.selectbox("From sheet", sheet_names, index=0)
        with col2:
            from_idx = sheet_names.index(from_sheet)
            to_sheet = st.selectbox(
                "To sheet",
                sheet_names[from_idx:],
                index=len(sheet_names[from_idx:]) - 1
            )
        to_idx = sheet_names.index(to_sheet)
        selected_sheets = sheet_names[from_idx: to_idx + 1]
        st.info(f"Range covers **{len(selected_sheets)} sheet(s)**: {', '.join(selected_sheets)}")
    
    if not selected_sheets:
        st.warning("Please select at least one sheet.")
        return
    
    zip_name = st.text_input("ZIP file name", value="Split_Sheets.zip")
    if not zip_name.endswith('.zip'):
        zip_name += '.zip'
    
    if st.button("Split & Download ZIP", type="primary"):
        zip_buffer = BytesIO()
        
        try:
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
                for sheet in selected_sheets:
                    uploaded_file.seek(0)
                    df = pd.read_excel(uploaded_file, sheet_name=sheet, engine=engine)
                    
                    sheet_buffer = BytesIO()
                    with pd.ExcelWriter(sheet_buffer, engine='xlsxwriter') as writer:
                        df.to_excel(writer, sheet_name=sheet[:31], index=False)
                    
                    safe_filename = "".join(c if c.isalnum() or c in (' ', '-', '_') else '_' for c in sheet)
                    zf.writestr(f"{safe_filename}.xlsx", sheet_buffer.getvalue())
            
            st.download_button(
                label="📥 Download ZIP",
                data=zip_buffer.getvalue(),
                file_name=zip_name,
                mime="application/zip",
                use_container_width=True
            )
            st.success(f"Split {len(selected_sheets)} sheets into individual Excel files inside the ZIP.")
        except Exception as e:
            st.error(f"Error splitting workbook: {e}")


if __name__ == "__main__":
    main_interface()

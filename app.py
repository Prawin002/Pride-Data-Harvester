import os
import zipfile
from io import BytesIO

import pandas as pd
import streamlit as st

from batch_processing import build_processed_zip, is_supported_file, read_tables
from data_processor import ERPDataProcessor
from excel_formatting import build_formats, format_worksheet
from session_config import SessionConfigManager
from vessel_config import VesselConfigManager

# Initialize session state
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
    
    activate_config_mode()
    
    # Sidebar for navigation
    with st.sidebar:
        st.header("Navigation")
        page = st.radio("Select Page:", ["Data Processing", "Excel Tools", "Vessel Configuration"])
        st.divider()
        admin_access_controls()
    
    if page == "Data Processing":
        data_processing_page()
    elif page == "Excel Tools":
        excel_tools_page()
    else:
        vessel_configuration_page()

def admin_pin() -> str:
    """Admin PIN from the ADMIN_PIN environment variable, defaulting to 2026."""
    pin = os.environ.get("ADMIN_PIN", "").strip().strip("'\"")
    return pin or "2026"


def activate_config_mode():
    """Point the app at the session demo configs or the master config file."""
    mode = "admin" if st.session_state.get("admin_mode") else "demo"
    if st.session_state.get("config_mode") == mode:
        return
    st.session_state.config_manager = VesselConfigManager() if mode == "admin" else SessionConfigManager()
    st.session_state.config_mode = mode


def admin_access_controls():
    """Sidebar unlock that switches between the public demo sandbox and admin mode."""
    if st.session_state.get("admin_mode"):
        st.caption("🔓 Admin mode — master configurations")
        if st.button("🔒 Lock / Exit Admin", use_container_width=True):
            st.session_state.admin_mode = False
            st.rerun()
        return
    
    st.caption("🔒 Public demo sandbox")
    with st.form("admin_login_form", clear_on_submit=True):
        pin = st.text_input(
            "Admin Access",
            type="password",
            placeholder="Admin Access",
            # Stops Chrome/Google Password Manager from offering to generate or
            # save a password for this PIN field.
            autocomplete="one-time-code",
            label_visibility="collapsed"
        )
        submitted = st.form_submit_button("Unlock", use_container_width=True)
    
    if submitted:
        entered = pin.strip()
        if entered and entered == admin_pin():
            st.session_state.admin_mode = True
            st.rerun()
        elif entered:
            st.error("Incorrect PIN")


def column_setup_section(selected_vessel, vessel_columns, uploaded_columns, unmapped_columns):
    """Add headers from the uploaded sheet to the vessel configuration, or remove configured ones."""
    flash = st.session_state.pop("processing_flash", None)
    if flash:
        st.success(flash)

    # Clear the picks, the search and the delete selection after a change is saved.
    if st.session_state.pop("reset_column_picks", False):
        st.session_state.column_picks = []
        st.session_state.column_search = ""
        st.session_state.column_search_box = ""
        st.session_state.columns_to_delete = []

    with st.expander("🔍 Column Setup", expanded=bool(unmapped_columns)):
        if unmapped_columns:
            st.info(f"Found {len(unmapped_columns)} columns not mapped for {selected_vessel}")
        else:
            st.caption("Every header in this sheet is already in the vessel configuration.")

        # Filter once, then the dropdown below keeps only the matches so several columns
        # can be picked in one go without retyping the search for each one.
        with st.form("column_search_form"):
            search_col, button_col = st.columns([4, 1], vertical_alignment="bottom")
            search_col.text_input(
                "Search column headers",
                key="column_search_box",
                placeholder="Type part of a header, e.g. ULSMDO"
            )
            if button_col.form_submit_button("🔎 Filter"):
                st.session_state.column_search = st.session_state.column_search_box

        query = st.session_state.get("column_search", "").strip().lower()
        matches = [column for column in unmapped_columns if query in column.lower()] if query else list(unmapped_columns)
        if query and not matches:
            st.caption(f"No unmapped column matches “{query}”.")
        picked = st.session_state.get("column_picks", [])
        # Keep earlier picks in the options so a new search never drops them.
        options = matches + [column for column in picked if column not in matches]

        additional_columns = st.multiselect(
            "Select additional columns to include:",
            options,
            key="column_picks",
            placeholder="Click each matching column you want",
            help="Search once above, then click as many matching columns as you like — "
                 "the list stays filtered, so there is no need to retype for every column."
        )

        if additional_columns and st.button("💾 Add selected columns to vessel configuration"):
            updated_columns = vessel_columns + [
                column for column in additional_columns if column not in vessel_columns
            ]
            if st.session_state.config_manager.update_vessel_columns(selected_vessel, updated_columns):
                st.session_state.processing_flash = (
                    f"Added {', '.join(additional_columns)} to {selected_vessel} configuration."
                )
                st.session_state.reset_column_picks = True
                st.rerun()
            else:
                st.error("Failed to update vessel configuration")

        st.divider()
        st.write(f"**Columns in {selected_vessel} configuration**")
        for column in vessel_columns:
            present = "in this sheet" if column in uploaded_columns else "⚠️ not in this sheet"
            st.write(f"• {column} — {present}")

        columns_to_delete = st.multiselect(
            "Select columns to delete",
            vessel_columns,
            key="columns_to_delete",
            placeholder="Tick the columns you want to delete"
        )

        if columns_to_delete and st.button("🗑 Delete selected columns"):
            remaining = [column for column in vessel_columns if column not in columns_to_delete]
            if not remaining:
                st.error("A vessel type needs at least one column.")
            elif st.session_state.config_manager.update_vessel_columns(selected_vessel, remaining):
                st.session_state.processing_flash = (
                    f"Removed {', '.join(columns_to_delete)} from {selected_vessel} configuration."
                )
                st.session_state.reset_column_picks = True
                st.rerun()
            else:
                st.error("Failed to update vessel configuration")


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
        selected_vessel = st.selectbox(
            "Select Vessel Type",
            vessel_types,
            index=None,
            placeholder="Type to search and pick a vessel type"
        )
    
    with col2:
        upload_mode = st.radio(
            "Upload option",
            ["Separate files", "Bulk ZIP archive"],
            horizontal=True,
            help="Add the consumption files one by one, or upload a ZIP that already contains them."
        )
    
    if not selected_vessel:
        st.info("Select a vessel type to continue.")
        return
    
    uploaded_file = None
    
    if upload_mode == "Separate files":
        # File uploader with error handling
        try:
            uploaded_files = st.file_uploader(
                "Upload consumption files (.xlsx, .xls, or .csv)",
                type=["xlsx", "xls", "csv"],
                accept_multiple_files=True,
                help="One file keeps the full sheet options below. Several files are processed separately and returned together in one ZIP."
            ) or []
        except Exception as e:
            st.error(f"File upload error: {e}")
            uploaded_files = []
        
        if len(uploaded_files) > 1:
            batch_process_files(
                [(f.name, f.getvalue()) for f in uploaded_files],
                selected_vessel
            )
            return
        
        if uploaded_files:
            uploaded_file = uploaded_files[0]
    else:
        uploaded_zip = st.file_uploader(
            "Upload a ZIP containing consumption files",
            type=["zip"],
            help="Every .xlsx, .xls and .csv file inside the ZIP is processed and returned together in one ZIP."
        )
        zip_files = extract_files_from_zip(uploaded_zip)
        if zip_files:
            batch_process_files(zip_files, selected_vessel)
        return
    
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

            # Columns ticked in Column Setup are included in this run's preview and download.
            additional_columns = [
                column
                for column in st.session_state.get("column_picks", [])
                if column in uploaded_columns and column not in vessel_columns
            ]
            final_columns = vessel_columns + additional_columns
            available_final_columns = [col for col in final_columns if col in uploaded_columns]
            
            if not available_final_columns:
                st.error("No matching columns found between uploaded file and vessel configuration.")
                column_setup_section(selected_vessel, vessel_columns, uploaded_columns, unmapped_columns)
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
                column_setup_section(selected_vessel, vessel_columns, uploaded_columns, unmapped_columns)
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

            # Column Setup is the last section on the page, under the processed preview.
            column_setup_section(selected_vessel, vessel_columns, uploaded_columns, unmapped_columns)

        except Exception as e:
            st.error(f"Error reading uploaded file: {e}")

def extract_files_from_zip(uploaded_zip):
    """Return [(file_name, file_bytes), ...] for every supported file inside the ZIP."""
    if not uploaded_zip:
        return []
    
    try:
        uploaded_zip.seek(0)
        with zipfile.ZipFile(BytesIO(uploaded_zip.read())) as zip_file:
            files = []
            for member in zip_file.infolist():
                if member.is_dir():
                    continue
                member_path = member.filename.replace("\\", "/")
                if member_path.startswith("__MACOSX/") or member_path.split("/")[-1].startswith("."):
                    continue
                file_name = member_path.split("/")[-1]
                if not is_supported_file(file_name):
                    continue
                files.append((file_name, zip_file.read(member)))
    except zipfile.BadZipFile:
        st.error("The uploaded file is not a valid ZIP archive.")
        return []
    except Exception as e:
        st.error(f"Error reading ZIP file: {e}")
        return []
    
    if not files:
        st.warning("No .xlsx, .xls or .csv files were found in the ZIP.")
        return []
    
    st.success(f"{len(files)} file(s) found in the ZIP.")
    return files


def batch_process_files(source_files, selected_vessel):
    """Process several files at once and return one ZIP with a separate processed file per input."""
    st.subheader("Batch Processing")
    st.caption(
        f"{len(source_files)} file(s) will be processed separately and returned together in one ZIP folder."
    )
    
    first_name, first_bytes = source_files[0]
    try:
        first_tables = read_tables(first_name, first_bytes)
    except Exception as e:
        st.error(f"Error reading {first_name}: {e}")
        return
    
    first_df = next(iter(first_tables.values()))
    if not st.session_state.data_processor.validate_data(first_df):
        return
    
    vessel_columns = st.session_state.config_manager.get_vessel_columns(selected_vessel)
    uploaded_columns = list(first_df.columns)
    matching_columns = [col for col in vessel_columns if col in uploaded_columns]
    missing_columns = st.session_state.config_manager.get_missing_columns(uploaded_columns, selected_vessel)
    
    if not matching_columns:
        st.error("No matching columns found between the uploaded files and vessel configuration.")
        return
    
    st.info(f"Using {len(matching_columns)} of {len(vessel_columns)} configured columns for {selected_vessel}.")
    if missing_columns:
        st.warning(f"⚠️ Missing columns for {selected_vessel}: {', '.join(missing_columns)}")
    
    with st.expander(f"Files to process ({len(source_files)})", expanded=False):
        for file_name, _ in source_files:
            st.write(f"• {file_name}")
    
    zip_name = st.text_input(
        "ZIP file name",
        value=f"{selected_vessel}_Processed_Files.zip",
        key="batch_zip_name"
    )
    if not zip_name.endswith(".zip"):
        zip_name += ".zip"
    
    if st.button("Process All Files", type="primary", key="batch_process_button"):
        try:
            with st.spinner("Processing files..."):
                zip_data, processed, skipped = build_processed_zip(
                    source_files,
                    matching_columns,
                    st.session_state.data_processor,
                    selected_vessel
                )
            
            if not processed:
                st.error("None of the uploaded files could be processed with the current vessel configuration.")
                return
            
            st.download_button(
                label=f"📥 Download ZIP ({len(processed)} files)",
                data=zip_data,
                file_name=zip_name,
                mime="application/zip",
                use_container_width=True,
                key="download_batch_zip"
            )
            st.success(f"Processed {len(processed)} file(s) into separate workbooks inside the ZIP.")
            if skipped:
                st.warning(f"Skipped (no matching data): {', '.join(skipped)}")
        except Exception as e:
            st.error(f"Error processing files: {e}")


def vessel_configuration_page():
    """Vessel configuration management interface"""
    st.header("Vessel Configuration Management")
    
    if st.session_state.get("config_mode") == "demo":
        st.info(
            "Demo mode: these sample configurations live only in your browser session "
            "and reset when it ends."
        )
    
    # Persistent section selector: unlike tabs it keeps the chosen section after
    # a rerun, so picking a column or deleting one does not jump back to View.
    sections = ["📋 View Configurations", "➕ Add Vessel Type", "✏️ Edit Configurations"]
    section = st.segmented_control(
        "Configuration section",
        sections,
        default=sections[0],
        key="config_section",
        label_visibility="collapsed"
    ) or sections[0]

    if section == sections[0]:
        view_configurations()
    elif section == sections[1]:
        add_vessel_type()
    else:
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

        flash = st.session_state.pop("vessel_config_flash", None)
        if flash:
            st.success(flash)

        st.write(f"**Editing: {selected_vessel}**")
        st.caption(f"{len(current_columns)} column(s) configured.")

        # Add columns: pick columns used by other vessel types, or type a new name.
        known_columns = sorted(
            {
                column
                for vessel in vessel_types
                for column in st.session_state.config_manager.get_vessel_columns(vessel)
            }
        )
        addable_columns = [column for column in known_columns if column not in current_columns]

        with st.form("add_columns_form", clear_on_submit=True):
            columns_to_add = st.multiselect(
                "Add columns",
                addable_columns,
                accept_new_options=True,
                placeholder="Pick columns, or type a new name and press Enter",
                help="Pick one or more columns above, then click Add Selected Columns."
            )
            add_clicked = st.form_submit_button("➕ Add Selected Columns", type="primary")

        if add_clicked:
            new_columns = [column for column in columns_to_add if column not in current_columns]
            if not new_columns:
                st.warning("Pick at least one column to add.")
            elif st.session_state.config_manager.update_vessel_columns(
                selected_vessel, current_columns + new_columns
            ):
                st.session_state.vessel_config_flash = (
                    f"Added {', '.join(new_columns)} to '{selected_vessel}'."
                )
                st.rerun()
            else:
                st.error("Failed to update vessel configuration.")

        # Delete a single existing column with one click.
        st.write("**Existing columns**")
        for index, column in enumerate(current_columns):
            name_col, delete_col = st.columns([6, 1])
            name_col.write(f"• {column}")
            if delete_col.button(
                "🗑 Delete",
                key=f"delete_column_{index}",
                help=f"Delete '{column}' from this vessel type"
            ):
                if len(current_columns) <= 1:
                    st.error("A vessel type needs at least one column.")
                elif st.session_state.config_manager.update_vessel_columns(
                    selected_vessel,
                    [existing for existing in current_columns if existing != column]
                ):
                    st.session_state.vessel_config_flash = (
                        f"Deleted '{column}' from '{selected_vessel}'."
                    )
                    st.rerun()
                else:
                    st.error("Failed to update vessel configuration.")

        st.divider()
        if st.button("Delete Vessel Type", type="secondary"):
            if st.session_state.config_manager.delete_vessel_type(selected_vessel):
                st.session_state.vessel_config_flash = (
                    f"Successfully deleted '{selected_vessel}' configuration."
                )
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


def create_csv_parts_zip(dataframe, original_filename, rows_per_file):
    """Create a ZIP containing CSV parts split by a maximum number of data rows."""
    if rows_per_file < 1:
        raise ValueError("Rows per file must be at least 1.")

    base_name = original_filename.rsplit(".", 1)[0]
    safe_base_name = "".join(
        char if char.isalnum() or char in (" ", "-", "_") else "_"
        for char in base_name
    ).strip() or "Split_CSV"

    zip_buffer = BytesIO()
    part_count = 0
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for part_count, start in enumerate(range(0, len(dataframe), rows_per_file), start=1):
            chunk = dataframe.iloc[start:start + rows_per_file]
            zip_file.writestr(
                f"{safe_base_name}_part_{part_count:03d}.csv",
                chunk.to_csv(index=False, encoding="utf-8-sig")
            )

    return zip_buffer.getvalue(), part_count


def create_merged_workbook(uploaded_files):
    """Combine uploaded workbook sheets and CSV tables into one Excel workbook."""
    output = BytesIO()
    used_sheet_names = set()
    merged_sheet_count = 0

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        formats = build_formats(writer.book)
        for uploaded_file in uploaded_files:
            if uploaded_file.name.lower().endswith(".csv"):
                uploaded_file.seek(0)
                source_sheets = [
                    (
                        uploaded_file.name.rsplit(".", 1)[0] or "CSV Data",
                        pd.read_csv(uploaded_file, encoding="utf-8-sig")
                    )
                ]
            else:
                engine = (
                    "openpyxl"
                    if uploaded_file.name.lower().endswith(".xlsx")
                    else "xlrd"
                )
                uploaded_file.seek(0)
                excel_file = pd.ExcelFile(uploaded_file, engine=engine)
                source_sheets = []
                for sheet_name in excel_file.sheet_names:
                    uploaded_file.seek(0)
                    source_sheets.append(
                        (
                            sheet_name,
                            pd.read_excel(
                                uploaded_file,
                                sheet_name=sheet_name,
                                engine=engine
                            )
                        )
                    )

            for sheet_name, dataframe in source_sheets:
                base = "".join(
                    char if char.isalnum() or char in (" ", "-", "_") else "_"
                    for char in sheet_name
                ).strip()[:28] or "Data"
                safe_name = base
                suffix = 1
                while safe_name in used_sheet_names:
                    suffix_text = f"_{suffix}"
                    safe_name = f"{base[:31 - len(suffix_text)]}{suffix_text}"
                    suffix += 1
                used_sheet_names.add(safe_name)
                dataframe.to_excel(writer, sheet_name=safe_name, index=False)
                format_worksheet(writer.book, writer.sheets[safe_name], dataframe, formats)
                merged_sheet_count += 1

    return output.getvalue(), merged_sheet_count


def merge_workbooks_tab():
    """Upload Excel workbooks and CSV files and combine their data into one workbook."""
    st.subheader("Merge Multiple Workbooks into One")
    st.markdown(
        "Upload two or more Excel or CSV files. Every Excel sheet and each CSV table "
        "will be combined into a single output workbook."
    )
    
    uploaded_files = st.file_uploader(
        "Upload files to merge (.xlsx, .xls, or .csv)",
        type=["xlsx", "xls", "csv"],
        accept_multiple_files=True,
        help="Select two or more files. CSV files are added as worksheets; duplicate worksheet names receive a suffix."
    )
    
    if not uploaded_files:
        st.info("Upload at least two files to get started.")
        return
    
    if len(uploaded_files) < 2:
        st.warning("Please upload at least two files to merge.")
        return
    
    st.success(f"{len(uploaded_files)} files ready to merge.")
    
    # Preview sheets from each file
    with st.expander("Preview sheet names per file", expanded=False):
        for f in uploaded_files:
            if f.name.lower().endswith(".csv"):
                csv_sheet_name = f.name.rsplit(".", 1)[0] or "CSV Data"
                st.write(f"**{f.name}** — CSV table will be added as sheet: {csv_sheet_name}")
            else:
                engine = 'openpyxl' if f.name.lower().endswith('.xlsx') else 'xlrd'
                f.seek(0)
                xf = pd.ExcelFile(f, engine=engine)
                st.write(f"**{f.name}** — sheets: {', '.join(xf.sheet_names)}")
    
    output_name = st.text_input("Output file name", value="Merged_Workbook.xlsx")
    if not output_name.endswith('.xlsx'):
        output_name += '.xlsx'
    
    if st.button("Merge Files", type="primary"):
        try:
            merged_data, merged_sheet_count = create_merged_workbook(uploaded_files)
            
            st.download_button(
                label="📥 Download Merged Workbook",
                data=merged_data,
                file_name=output_name,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
            st.success(f"Merged {merged_sheet_count} sheets into one workbook.")
        except Exception as e:
            st.error(f"Error merging files: {e}")


def split_workbook_tab():
    """Upload one multi-sheet workbook and split selected sheets into separate Excel files in a ZIP"""
    st.subheader("Split a Workbook into Separate Files")
    st.markdown(
        "Upload a multi-sheet Excel file. Choose which sheets (or a range) to extract. "
        "Each selected sheet is saved as its own Excel file. For CSV files, choose a maximum "
        "number of rows per output CSV. Files are bundled into a single ZIP download."
    )
    
    uploaded_file = st.file_uploader(
        "Upload an Excel workbook or CSV file to split",
        type=["xlsx", "xls", "csv"],
        key="split_uploader",
        help="Excel workbooks are split by worksheet; CSV files are split into row-based CSV parts."
    )
    
    if not uploaded_file:
        st.info("Upload an Excel workbook or CSV file to get started.")
        return

    if uploaded_file.name.lower().endswith(".csv"):
        try:
            uploaded_file.seek(0)
            csv_df = pd.read_csv(uploaded_file, encoding="utf-8-sig")
        except Exception as e:
            st.error(f"Error reading CSV file: {e}")
            return

        if csv_df.empty:
            st.warning("This CSV has no data rows to split.")
            return

        st.write(f"Found **{len(csv_df):,} data rows** in the CSV.")
        rows_per_file = st.number_input(
            "Maximum data rows per CSV part",
            min_value=1,
            value=1000,
            step=100,
            key="split_csv_rows_per_file"
        )
        part_count = (len(csv_df) + rows_per_file - 1) // rows_per_file
        st.caption(f"This will create {part_count:,} CSV part(s), each with its header row.")

        zip_name = st.text_input(
            "ZIP file name",
            value="Split_CSV.zip",
            key="split_csv_zip_name"
        )
        if not zip_name.endswith(".zip"):
            zip_name += ".zip"

        if st.button("Split CSV & Download ZIP", type="primary", key="split_csv_button"):
            try:
                zip_data, created_parts = create_csv_parts_zip(
                    csv_df, uploaded_file.name, rows_per_file
                )
                st.download_button(
                    label="📥 Download ZIP",
                    data=zip_data,
                    file_name=zip_name,
                    mime="application/zip",
                    use_container_width=True,
                    key="download_split_csv_zip"
                )
                st.success(f"Split the CSV into {created_parts} CSV files inside the ZIP.")
            except Exception as e:
                st.error(f"Error splitting CSV: {e}")
        return
    
    engine = 'openpyxl' if uploaded_file.name.lower().endswith('.xlsx') else 'xlrd'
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
                        format_worksheet(writer.book, writer.sheets[sheet[:31]], df)
                    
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

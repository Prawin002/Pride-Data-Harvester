import pandas as pd
import streamlit as st
from io import BytesIO
from typing import List, Tuple, Optional
import xlsxwriter

class ERPDataProcessor:
    """Handles ERP data processing and Excel export functionality"""
    
    def __init__(self):
        pass
    
    def process_data(self, df: pd.DataFrame, selected_columns: List[str]) -> pd.DataFrame:
        """Process the uploaded data by filtering selected columns"""
        try:
            # Filter the dataframe to include only selected columns that exist
            available_columns = [col for col in selected_columns if col in df.columns]
            
            if not available_columns:
                st.error("No matching columns found in the uploaded file.")
                return pd.DataFrame()
            
            processed_df = df[available_columns]
            return processed_df
            
        except Exception as e:
            st.error(f"Error processing data: {e}")
            return pd.DataFrame()
    
    def create_excel_download(self, df: pd.DataFrame, vessel_type: str) -> Tuple[bytes, str]:
        """Create formatted Excel file for download"""
        output = BytesIO()
        
        try:
            with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
                df.to_excel(writer, index=False, sheet_name="ERP Data")
                workbook = writer.book
                worksheet = writer.sheets["ERP Data"]
                
                # Create format with borders and text wrapping
                bordered_wrap_format = workbook.add_format({
                    'border': 1,
                    'text_wrap': True,
                    'valign': 'top',
                    'align': 'center'
                })
                
                # Create date format
                date_format = workbook.add_format({
                    'border': 1,
                    'text_wrap': True,
                    'valign': 'top',
                    'align': 'center',
                    'num_format': 'dd/mm/yyyy'
                })
                
                # Apply formatting to all cells
                (max_row, max_col) = df.shape
                if max_row > 0 and max_col > 0:
                    worksheet.conditional_format(0, 0, max_row, max_col - 1,
                                               {'type': 'no_errors', 'format': bordered_wrap_format})
                    
                    # Auto-fit column widths and apply date formatting
                    for idx, col in enumerate(df.columns):
                        # Check if column contains date-related data
                        is_date_column = any(keyword in col.lower() for keyword in ['date', 'time'])
                        
                        # Calculate the maximum width needed for this column
                        max_width = max(
                            len(str(col)),  # Header width
                            df[col].astype(str).str.len().max() if not df[col].empty else 0  # Content width
                        )
                        # Set minimum width of 10 and maximum width of 50 for readability
                        adjusted_width = min(max(max_width + 2, 10), 50)
                        
                        # Apply date formatting to date columns
                        if is_date_column and max_row > 0:
                            worksheet.set_column(idx, idx, adjusted_width, date_format)
                        else:
                            worksheet.set_column(idx, idx, adjusted_width)
            
            filename = f"{vessel_type}_ERP_Processed.xlsx"
            return output.getvalue(), filename
            
        except Exception as e:
            st.error(f"Error creating Excel file: {e}")
            return b"", ""
    
    def validate_data(self, df: pd.DataFrame) -> bool:
        """Validate the uploaded data"""
        if df.empty:
            st.error("The uploaded file is empty.")
            return False
        
        if df.columns.empty:
            st.error("The uploaded file has no columns.")
            return False
        
        return True
    
    def preview_data(self, df: pd.DataFrame, max_rows: int = 5) -> None:
        """Display a preview of the data"""
        st.subheader("Data Preview:")
        st.dataframe(df.head(max_rows), use_container_width=True)
        st.caption(f"Showing first {min(max_rows, len(df))} rows of {len(df)} total rows")

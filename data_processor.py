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
        """Create Excel file for download with comprehensive formatting"""
        output = BytesIO()
        
        try:
            # Use xlsxwriter for formatting capabilities
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                df.to_excel(writer, index=False, sheet_name='Sheet1')
                
                workbook = writer.book
                worksheet = writer.sheets['Sheet1']
                
                # Define formats
                # Date format: mm/dd/yyyy hh:mm with borders
                date_format = workbook.add_format({
                    'num_format': 'mm/dd/yyyy hh:mm',
                    'border': 1
                })
                
                # Regular cell format with borders
                cell_format = workbook.add_format({
                    'border': 1
                })
                
                # Header format: bold with borders
                header_format = workbook.add_format({
                    'bold': True,
                    'border': 1
                })
                
                # Apply header formatting to first row
                for col_idx, col_name in enumerate(df.columns):
                    worksheet.write(0, col_idx, col_name, header_format)
                
                # Apply formatting to data rows
                date_columns = ['Report Date', 'UTC Date & Time']
                
                for col_idx, col_name in enumerate(df.columns):
                    if col_name in date_columns:
                        # Apply date format to data cells (starting from row 1)
                        for row_idx in range(1, len(df) + 1):
                            worksheet.write(row_idx, col_idx, df.iloc[row_idx-1, col_idx], date_format)
                    else:
                        # Apply regular cell format to data cells
                        for row_idx in range(1, len(df) + 1):
                            worksheet.write(row_idx, col_idx, df.iloc[row_idx-1, col_idx], cell_format)
                
                # Auto-fit all columns
                for col_idx, col_name in enumerate(df.columns):
                    # Calculate column width based on content
                    max_length = max(
                        len(str(col_name)),  # Header length
                        df.iloc[:, col_idx].astype(str).str.len().max() if not df.empty else 0  # Max data length
                    )
                    # Set column width with some padding
                    worksheet.set_column(col_idx, col_idx, max_length + 2)
            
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

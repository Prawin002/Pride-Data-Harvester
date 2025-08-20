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
        """Create Excel file for download with date formatting for specific columns"""
        output = BytesIO()
        
        try:
            # Use xlsxwriter for date formatting capabilities
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                df.to_excel(writer, index=False, sheet_name='Sheet1')
                
                workbook = writer.book
                worksheet = writer.sheets['Sheet1']
                
                # Create date format: mm/dd/yyyy hh:mm
                date_format = workbook.add_format({'num_format': 'mm/dd/yyyy hh:mm'})
                
                # Apply date formatting to specific columns
                date_columns = ['Report Date', 'UTC Date & Time']
                
                for col_idx, col_name in enumerate(df.columns):
                    if col_name in date_columns:
                        # Apply date format to entire column (starting from row 1, skipping header)
                        worksheet.set_column(col_idx, col_idx, None, date_format)
            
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

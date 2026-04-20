import pandas as pd
import numpy as np
import streamlit as st
from io import BytesIO
from typing import List, Tuple, Optional, Dict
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
            
            processed_df = df[available_columns].copy()
            
            # Clean data for better compatibility
            processed_df = self._clean_dataframe(processed_df)
            
            return processed_df
            
        except Exception as e:
            st.error(f"Error processing data: {e}")
            return pd.DataFrame()
    
    def _clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean dataframe for better Arrow compatibility and Excel export"""
        df_cleaned = df.copy()
        
        # Convert all columns to string first to avoid mixed type issues
        for col in df_cleaned.columns:
            if df_cleaned[col].dtype == 'object':
                # Handle mixed types by converting to string
                df_cleaned[col] = df_cleaned[col].astype(str)
                # Replace 'nan' strings back to actual NaN
                df_cleaned[col] = df_cleaned[col].replace('nan', pd.NA)
        
        # Handle infinite values and NaN for numeric columns
        numeric_columns = df_cleaned.select_dtypes(include=[np.number]).columns
        for col in numeric_columns:
            # Replace inf and -inf with NaN
            df_cleaned[col] = df_cleaned[col].replace([np.inf, -np.inf], pd.NA)
            # Fill NaN values with 0 for numeric columns to avoid Excel errors
            df_cleaned[col] = df_cleaned[col].fillna(0)
        
        # Fill NaN values in text columns with empty string
        text_columns = df_cleaned.select_dtypes(include=['object', 'string']).columns
        for col in text_columns:
            df_cleaned[col] = df_cleaned[col].fillna('')
        
        return df_cleaned
    
    def create_excel_download(self, df: pd.DataFrame, vessel_type: str) -> Tuple[bytes, str]:
        """Create Excel file for download with comprehensive formatting"""
        output = BytesIO()
        
        try:
            # Prepare dataframe for Excel export (handle NaN/inf values)
            df_clean = self._prepare_for_excel(df)
            
            # Use xlsxwriter to handle NaN/inf values
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                df_clean.to_excel(writer, index=False, sheet_name='ERP Data')
                
                workbook = writer.book
                worksheet = writer.sheets['ERP Data']
                
                # Define formats
                # Date format: mm/dd/yyyy hh:mm with borders
                date_format = workbook.add_format({
                    'num_format': 'mm/dd/yyyy hh:mm',
                    'border': 1,
                    'text_wrap': True,
                    'valign': 'top'
                })
                
                # Regular cell format with borders
                cell_format = workbook.add_format({
                    'border': 1,
                    'text_wrap': True,
                    'valign': 'top'
                })
                
                # Header format: bold with borders
                header_format = workbook.add_format({
                    'bold': True,
                    'border': 1,
                    'text_wrap': True,
                    'valign': 'top'
                })
                
                # Apply header formatting to first row
                for col_idx, col_name in enumerate(df_clean.columns):
                    worksheet.write(0, col_idx, col_name, header_format)
                
                # Apply formatting to data rows
                date_columns = ['Report Date', 'UTC Date & Time']
                
                for col_idx, col_name in enumerate(df_clean.columns):
                    if col_name in date_columns:
                        # Apply date format to data cells (starting from row 1)
                        for row_idx in range(1, len(df_clean) + 1):
                            cell_value = df_clean.iloc[row_idx-1, col_idx]
                            # Handle potential problematic values
                            if pd.isna(cell_value) or str(cell_value).lower() in ['nan', 'inf', '-inf']:
                                cell_value = ''
                            worksheet.write(row_idx, col_idx, cell_value, date_format)
                    else:
                        # Apply regular cell format to data cells
                        for row_idx in range(1, len(df_clean) + 1):
                            cell_value = df_clean.iloc[row_idx-1, col_idx]
                            # Handle potential problematic values
                            if pd.isna(cell_value) or str(cell_value).lower() in ['nan', 'inf', '-inf']:
                                cell_value = ''
                            worksheet.write(row_idx, col_idx, cell_value, cell_format)
                
                # Auto-fit all columns
                for col_idx, col_name in enumerate(df_clean.columns):
                    # Calculate column width based on content
                    max_length = max(
                        len(str(col_name)),  # Header length
                        df_clean.iloc[:, col_idx].astype(str).str.len().max() if not df_clean.empty else 0  # Max data length
                    )
                    # Set column width with some padding, max 50 characters
                    worksheet.set_column(col_idx, col_idx, min(max_length + 2, 50))
            
            filename = f"{vessel_type}_ERP_Processed.xlsx"
            return output.getvalue(), filename
            
        except Exception as e:
            st.error(f"Error creating Excel file: {e}")
            return b"", ""
    
    def create_multi_sheet_excel_download(self, sheets: Dict[str, pd.DataFrame], vessel_type: str) -> Tuple[bytes, str]:
        """Create a single Excel workbook with multiple sheets, one per processed sheet"""
        output = BytesIO()
        
        try:
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                workbook = writer.book
                
                date_format = workbook.add_format({
                    'num_format': 'mm/dd/yyyy hh:mm',
                    'border': 1,
                    'text_wrap': True,
                    'valign': 'top'
                })
                cell_format = workbook.add_format({
                    'border': 1,
                    'text_wrap': True,
                    'valign': 'top'
                })
                header_format = workbook.add_format({
                    'bold': True,
                    'border': 1,
                    'text_wrap': True,
                    'valign': 'top'
                })
                
                date_columns = ['Report Date', 'UTC Date & Time']
                
                for sheet_name, df in sheets.items():
                    df_clean = self._prepare_for_excel(df)
                    
                    # Truncate sheet name to Excel's 31-char limit
                    safe_sheet_name = sheet_name[:31]
                    
                    df_clean.to_excel(writer, index=False, sheet_name=safe_sheet_name)
                    worksheet = writer.sheets[safe_sheet_name]
                    
                    # Apply header formatting
                    for col_idx, col_name in enumerate(df_clean.columns):
                        worksheet.write(0, col_idx, col_name, header_format)
                    
                    # Apply cell formatting
                    for col_idx, col_name in enumerate(df_clean.columns):
                        fmt = date_format if col_name in date_columns else cell_format
                        for row_idx in range(1, len(df_clean) + 1):
                            cell_value = df_clean.iloc[row_idx - 1, col_idx]
                            if pd.isna(cell_value) or str(cell_value).lower() in ['nan', 'inf', '-inf']:
                                cell_value = ''
                            worksheet.write(row_idx, col_idx, cell_value, fmt)
                    
                    # Auto-fit columns
                    for col_idx, col_name in enumerate(df_clean.columns):
                        max_length = max(
                            len(str(col_name)),
                            df_clean.iloc[:, col_idx].astype(str).str.len().max() if not df_clean.empty else 0
                        )
                        worksheet.set_column(col_idx, col_idx, min(max_length + 2, 50))
            
            filename = f"{vessel_type}_ERP_Processed.xlsx"
            return output.getvalue(), filename
        
        except Exception as e:
            st.error(f"Error creating Excel file: {e}")
            return b"", ""

    def _prepare_for_excel(self, df: pd.DataFrame) -> pd.DataFrame:
        """Prepare dataframe specifically for Excel export by handling problematic values"""
        df_excel = df.copy()
        
        # Replace any remaining NaN, inf, -inf values
        for col in df_excel.columns:
            if df_excel[col].dtype in ['float64', 'float32', 'int64', 'int32']:
                # For numeric columns, replace NaN/inf with 0
                df_excel[col] = df_excel[col].replace([np.inf, -np.inf], 0)
                df_excel[col] = df_excel[col].fillna(0)
            else:
                # For text columns, replace NaN with empty string
                df_excel[col] = df_excel[col].fillna('')
                # Convert any remaining problematic values to string
                df_excel[col] = df_excel[col].astype(str)
                df_excel[col] = df_excel[col].replace(['nan', 'inf', '-inf'], '')
        
        return df_excel
    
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

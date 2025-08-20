# Enhanced ERP Data Processor

## Overview

The Enhanced ERP Data Processor is a Streamlit-based web application designed to process Enterprise Resource Planning (ERP) data for maritime vessel operations. The application allows users to upload Excel files containing vessel consumption data and process them based on configurable vessel-specific column mappings. It supports different vessel types (Ultramax, Capesize) with their unique data structures and provides functionality to filter, process, and export the data in formatted Excel files.

**Recent Updates (Aug 2025):**
- Added Replit Authentication system with automatic user detection
- Implemented comprehensive data cleaning for Arrow compatibility and Excel export
- Fixed NaN/INF value handling in Excel exports with proper formatting
- Enhanced error handling for mixed data types in columns

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: Streamlit web application framework
- **UI Structure**: Multi-page application with sidebar navigation
- **Pages**: Data Processing page for file upload and processing, Vessel Configuration page for managing vessel types and column mappings
- **State Management**: Uses Streamlit session state to maintain application state across page interactions

### Backend Architecture
- **Modular Design**: Three main components separated into distinct modules:
  - `app.py`: Main application entry point and UI orchestration
  - `data_processor.py`: Data processing logic and Excel export functionality
  - `vessel_config.py`: Configuration management for vessel types and column mappings
- **Data Processing**: Pandas-based data manipulation for filtering and transforming uploaded Excel files
- **Configuration Management**: JSON-based configuration system for storing vessel-specific column mappings

### Data Storage Solutions
- **Configuration Storage**: JSON file (`config.json`) for persistent storage of vessel configurations
- **File Handling**: In-memory processing of uploaded Excel files using BytesIO streams
- **Export Format**: Excel files generated using xlsxwriter engine with formatting (borders, text wrapping, alignment)

### Key Design Patterns
- **Separation of Concerns**: Clear separation between UI logic, data processing, and configuration management
- **Factory Pattern**: VesselConfigManager acts as a factory for vessel-specific configurations
- **Template Method**: Data processing follows a consistent pattern regardless of vessel type

### Data Flow Architecture
1. User selects vessel type from configured options
2. User uploads Excel file containing consumption data
3. System filters data based on vessel-specific column mappings
4. Processed data is displayed and made available for download
5. Export generates formatted Excel file with proper styling

## External Dependencies

### Core Libraries
- **Streamlit**: Web application framework for building the user interface
- **Pandas**: Data manipulation and analysis library for processing Excel files
- **xlsxwriter**: Excel file creation and formatting engine

### File Format Support
- **Excel Files**: Primary input format (.xlsx) for consumption data
- **JSON Configuration**: Configuration file format for vessel type definitions

### Python Standard Library
- **os**: File system operations for configuration management
- **json**: JSON parsing and serialization for configuration storage
- **io.BytesIO**: In-memory byte stream handling for file operations
- **typing**: Type hints for better code maintainability

### Data Processing Dependencies
- **Excel Reading**: Pandas Excel engine for reading uploaded files
- **Data Filtering**: Column-based filtering using pandas DataFrame operations
- **Export Formatting**: xlsxwriter for creating professionally formatted Excel exports with borders, text wrapping, and alignment
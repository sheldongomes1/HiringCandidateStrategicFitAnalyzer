import os
import logging
import PyPDF2
from io import StringIO

def extract_text_from_pdf(file_path):
    """Extract text from PDF file"""
    try:
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            text = ""
            
            for page_num in range(len(pdf_reader.pages)):
                page = pdf_reader.pages[page_num]
                text += page.extract_text() + "\n"
            
            return text.strip()
            
    except Exception as e:
        logging.error(f"Error extracting text from PDF {file_path}: {str(e)}")
        return None

def extract_text_from_txt(file_path):
    """Extract text from TXT file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read().strip()
            
    except UnicodeDecodeError:
        # Try with different encoding
        try:
            with open(file_path, 'r', encoding='latin-1') as file:
                return file.read().strip()
        except Exception as e:
            logging.error(f"Error extracting text from TXT {file_path}: {str(e)}")
            return None
            
    except Exception as e:
        logging.error(f"Error extracting text from TXT {file_path}: {str(e)}")
        return None

def extract_text_from_file(file_path):
    """
    Main function to extract text from either PDF or TXT file
    """
    if not os.path.exists(file_path):
        logging.error(f"File not found: {file_path}")
        return None
    
    file_extension = os.path.splitext(file_path)[1].lower()
    
    if file_extension == '.pdf':
        return extract_text_from_pdf(file_path)
    elif file_extension == '.txt':
        return extract_text_from_txt(file_path)
    else:
        logging.error(f"Unsupported file type: {file_extension}")
        return None

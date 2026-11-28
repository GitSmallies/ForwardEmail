"""
Yahoo Email Forwarder
Connects to multiple Yahoo email accounts, forwards new emails to a primary account,
and moves them to trash after successful forwarding.
"""

import imaplib
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import email
from email.header import decode_header
import time
import sys
from typing import List, Tuple, Dict
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('email_forwarder.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class YahooEmailForwarder:
    """Handles forwarding emails from Yahoo accounts to a primary account."""
    
    IMAP_SERVER = 'imap.mail.yahoo.com'
    SMTP_SERVER = 'smtp.mail.yahoo.com'
    IMAP_PORT = 993
    SMTP_PORT = 465
    
    def __init__(self, primary_email: str, primary_password: str):
        """
        Initialize the forwarder with primary email credentials.
        
        Args:
            primary_email: Primary email address to forward to
            primary_password: Primary email password or app password
        """
        self.primary_email = primary_email
        self.primary_password = primary_password
        self.processed_emails = set()
    
    def connect_imap(self, email_account: str, password: str) -> imaplib.IMAP4_SSL:
        """
        Connect to Yahoo IMAP server.
        
        Args:
            email_account: Email address to connect
            password: Email password or app password
            
        Returns:
            IMAP4_SSL connection object
        """
        try:
            imap = imaplib.IMAP4_SSL(self.IMAP_SERVER, self.IMAP_PORT)
            imap.login(email_account, password)
            logger.info(f"Successfully connected to IMAP for {email_account}")
            return imap
        except imaplib.IMAP4.error as e:
            logger.error(f"IMAP connection failed for {email_account}: {e}")
            raise
    
    def connect_smtp(self) -> smtplib.SMTP_SSL:
        """
        Connect to Yahoo SMTP server using primary credentials.
        
        Returns:
            SMTP_SSL connection object
        """
        try:
            smtp = smtplib.SMTP_SSL(self.SMTP_SERVER, self.SMTP_PORT)
            smtp.login(self.primary_email, self.primary_password)
            logger.info("Successfully connected to SMTP server")
            return smtp
        except smtplib.SMTPException as e:
            logger.error(f"SMTP connection failed: {e}")
            raise
    
    def decode_email_subject(self, subject_bytes) -> str:
        """
        Decode email subject from bytes.
        
        Args:
            subject_bytes: Subject in bytes format
            
        Returns:
            Decoded subject string
        """
        try:
            decoded_parts = decode_header(subject_bytes)
            subject = ""
            for part, encoding in decoded_parts:
                if isinstance(part, bytes):
                    subject += part.decode(encoding or 'utf-8', errors='ignore')
                else:
                    subject += part
            return subject
        except Exception as e:
            logger.warning(f"Could not decode subject: {e}")
            return "[Unable to decode subject]"
    
    def forward_email(self, smtp, original_email, from_email: str) -> bool:
        """
        Forward an email to the primary account.
        
        Args:
            smtp: SMTP connection object
            original_email: Email message object
            from_email: Original sender's email
            
        Returns:
            True if forwarding successful, False otherwise
        """
        try:
            # Create forward message
            msg = MIMEMultipart()
            msg['From'] = self.primary_email
            msg['To'] = self.primary_email
            
            # Get original subject
            original_subject = original_email.get('Subject', '[No Subject]')
            if isinstance(original_subject, bytes):
                original_subject = self.decode_email_subject(original_subject)
            
            msg['Subject'] = f"[Forwarded] {original_subject}"
            
            # Create body with forwarding header
            forward_header = f"""
---------- Forwarded Message ----------
From: {original_email.get('From', 'Unknown')}
Date: {original_email.get('Date', 'Unknown')}
Subject: {original_subject}
To: {original_email.get('To', 'Unknown')}

"""
            
            # Get email body
            body = self._extract_body(original_email)
            msg_body = forward_header + body
            
            msg.attach(MIMEText(msg_body, 'plain', 'utf-8'))
            
            # Attach original attachments if any
            self._attach_parts(original_email, msg)
            
            # Send email
            smtp.send_message(msg)
            logger.info(f"Successfully forwarded email from {from_email} with subject: {original_subject}")
            return True
            
        except Exception as e:
            logger.error(f"Error forwarding email from {from_email}: {e}")
            return False
    
    def _extract_body(self, msg) -> str:
        """Extract the main body text from email message."""
        body = ""
        try:
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == 'text/plain':
                        payload = part.get_payload(decode=True)
                        if payload:
                            body = payload.decode('utf-8', errors='ignore')
                            break
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    body = payload.decode('utf-8', errors='ignore')
        except Exception as e:
            logger.warning(f"Could not extract body: {e}")
            body = "[Unable to extract body]"
        
        return body or "[Empty body]"
    
    def _attach_parts(self, source_msg, target_msg):
        """Attach non-text parts from source message to target message."""
        try:
            if source_msg.is_multipart():
                for part in source_msg.walk():
                    if part.get_content_disposition() == 'attachment':
                        target_msg.attach(part)
        except Exception as e:
            logger.warning(f"Could not attach parts: {e}")
    
    def move_to_trash(self, imap, msg_id: str, email_account: str) -> bool:
        """
        Move email to trash folder.
        
        Args:
            imap: IMAP connection object
            msg_id: Message ID
            email_account: Email account being processed
            
        Returns:
            True if successful, False otherwise
        """
        try:
            imap.copy(msg_id, '[Gmail]/Trash')
            imap.store(msg_id, '+FLAGS', '\\Deleted')
            logger.info(f"Moved email {msg_id} to trash in {email_account}")
            return True
        except imaplib.IMAP4.error as e:
            logger.error(f"Error moving email {msg_id} to trash: {e}")
            return False
    
    def process_account(self, email_account: str, email_password: str, 
                       since_date: str = None) -> Dict[str, int]:
        """
        Process emails from a single Yahoo account.
        
        Args:
            email_account: Email address to process
            email_password: Email password or app password
            since_date: Optional date filter (format: '01-Jan-2024')
            
        Returns:
            Dictionary with statistics
        """
        stats = {'forwarded': 0, 'failed': 0, 'trashed': 0, 'errors': 0}
        
        imap = None
        smtp = None
        
        try:
            # Connect to both servers
            imap = self.connect_imap(email_account, email_password)
            smtp = self.connect_smtp()
            
            # Select INBOX
            imap.select('INBOX')
            
            # Search for unseen emails (or since date if specified)
            if since_date:
                status, msg_ids = imap.search(None, f'SINCE {since_date}')
            else:
                status, msg_ids = imap.search(None, 'UNSEEN')
            
            if status != 'OK':
                logger.error(f"Error searching emails in {email_account}")
                stats['errors'] += 1
                return stats
            
            msg_ids = msg_ids[0].split()
            
            if not msg_ids:
                logger.info(f"No new emails found in {email_account}")
                return stats
            
            logger.info(f"Found {len(msg_ids)} new emails in {email_account}")
            
            # Process each email
            for msg_id in msg_ids:
                try:
                    # Fetch email
                    status, msg_data = imap.fetch(msg_id, '(RFC822)')
                    if status != 'OK':
                        logger.error(f"Error fetching email {msg_id}")
                        stats['errors'] += 1
                        continue
                    
                    # Parse email
                    email_body = msg_data[0][1]
                    message = email.message_from_bytes(email_body)
                    from_email = message.get('From', 'Unknown')
                    
                    # Skip if already processed (duplicate protection)
                    email_hash = hash(f"{from_email}{message.get('Date')}{message.get('Subject')}")
                    if email_hash in self.processed_emails:
                        logger.debug(f"Skipping already processed email from {from_email}")
                        continue
                    
                    # Forward email
                    if self.forward_email(smtp, message, from_email):
                        stats['forwarded'] += 1
                        
                        # Move to trash
                        if self.move_to_trash(imap, msg_id, email_account):
                            stats['trashed'] += 1
                        else:
                            logger.warning(f"Failed to move email {msg_id} to trash")
                        
                        self.processed_emails.add(email_hash)
                    else:
                        stats['failed'] += 1
                    
                    # Small delay to avoid rate limiting
                    time.sleep(0.5)
                    
                except Exception as e:
                    logger.error(f"Error processing email {msg_id}: {e}")
                    stats['errors'] += 1
                    continue
            
        except Exception as e:
            logger.error(f"Fatal error processing account {email_account}: {e}")
            stats['errors'] += 1
        
        finally:
            if imap:
                imap.close()
                imap.logout()
            if smtp:
                smtp.quit()
        
        return stats
    
    def process_multiple_accounts(self, accounts: List[Tuple[str, str]], 
                                 since_date: str = None) -> Dict:
        """
        Process emails from multiple Yahoo accounts.
        
        Args:
            accounts: List of (email, password) tuples
            since_date: Optional date filter
            
        Returns:
            Dictionary with aggregated statistics
        """
        all_stats = {}
        
        logger.info(f"Starting email forwarding for {len(accounts)} accounts")
        
        for email_account, email_password in accounts:
            logger.info(f"Processing {email_account}...")
            stats = self.process_account(email_account, email_password, since_date)
            all_stats[email_account] = stats
            
            logger.info(f"Stats for {email_account}: Forwarded={stats['forwarded']}, "
                       f"Failed={stats['failed']}, Trashed={stats['trashed']}, "
                       f"Errors={stats['errors']}")
        
        return all_stats


def main():
    """Main function to run the email forwarder."""
    
    # Configuration
    PRIMARY_EMAIL = "your_primary_email@yahoo.com"
    PRIMARY_PASSWORD = "your_app_password"  # Use Yahoo app password, not account password
    
    # List of secondary accounts to forward from
    SECONDARY_ACCOUNTS = [
        ("secondary1@yahoo.com", "secondary1_app_password"),
        ("secondary2@yahoo.com", "secondary2_app_password"),
        # Add more accounts as needed
    ]
    
    # Optional: Filter emails from a specific date
    # SINCE_DATE = "01-Jan-2024"
    SINCE_DATE = None
    
    try:
        # Initialize forwarder
        forwarder = YahooEmailForwarder(PRIMARY_EMAIL, PRIMARY_PASSWORD)
        
        # Process all accounts
        results = forwarder.process_multiple_accounts(SECONDARY_ACCOUNTS, SINCE_DATE)
        
        # Print summary
        print("\n" + "="*50)
        print("EMAIL FORWARDING SUMMARY")
        print("="*50)
        for account, stats in results.items():
            print(f"\n{account}:")
            print(f"  ✓ Forwarded: {stats['forwarded']}")
            print(f"  ✗ Failed: {stats['failed']}")
            print(f"  🗑️  Trashed: {stats['trashed']}")
            print(f"  ⚠️  Errors: {stats['errors']}")
        print("="*50)
        
        logger.info("Email forwarding completed successfully")
        
    except Exception as e:
        logger.error(f"Fatal error in main: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
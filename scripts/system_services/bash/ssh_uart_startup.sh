#!/bin/bash
#
# Configure baud, 8N1 (adjust to your needs) and send the ASCII payload.
#
UART_DEV="/dev/ttyTHS1"        # ← change to your UART node
BAUD=115200

# give sshd a moment to settle
sleep 2

# configure the line
stty -F "$UART_DEV" raw "$BAUD" cs8 -cstopb -parenb

# send your ASCII string (no newline here; add \n if you like)
echo -e "STATUSSSH READY\r" > "$UART_DEV"

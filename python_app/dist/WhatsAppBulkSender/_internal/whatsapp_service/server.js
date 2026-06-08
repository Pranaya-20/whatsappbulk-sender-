const express = require("express");
const {
  default: makeWASocket,
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion
} = require("@whiskeysockets/baileys");
const QRCode = require("qrcode");
const qrcodeTerminal = require("qrcode-terminal");
const pino = require("pino");
const path = require("path");
const fs = require("fs");

const app = express();
app.use(express.json());

let sock = null;
let connectionStatus = "disconnected"; // "disconnected", "connecting", "qr", "connected"
let qrCodeBase64 = null;

// Baileys logging options: set level to 'silent' or 'error' to prevent excessive console logs
const logger = pino({ level: "info" });

async function start() {
  const authPath = process.env.WA_AUTH_PATH || "./auth_info";
  const { state, saveCreds } = await useMultiFileAuthState(authPath);

  // Fetch the latest WA Web version to avoid connection errors
  let version = [2, 3000, 1017531287]; // Fallback version
  try {
    const latestVersion = await fetchLatestBaileysVersion();
    version = latestVersion.version;
    console.log(`Using WhatsApp Web version: ${version.join(".")}, isLatest: ${latestVersion.isLatest}`);
  } catch (err) {
    console.warn("Failed to fetch latest Baileys version, using fallback: ", err.message);
  }

  sock = makeWASocket({
    auth: state,
    logger: logger,
    printQRInTerminal: false,
    version: version
  });

  sock.ev.on("creds.update", saveCreds);

  sock.ev.on("connection.update", async (update) => {
    const { connection, lastDisconnect, qr } = update;

    if (qr) {
      connectionStatus = "qr";
      try {
        // Generate base64 data URL for the Python GUI
        qrCodeBase64 = await QRCode.toDataURL(qr);
        // Also print to terminal for convenience
        console.log("\n--- WHATSAPP AUTHENTICATION QR ---");
        qrcodeTerminal.generate(qr, { small: true });
        console.log("----------------------------------\n");
      } catch (err) {
        console.error("Error generating QR code:", err);
      }
    }

    if (connection === "connecting") {
      connectionStatus = "connecting";
      console.log("Connecting to WhatsApp...");
    }

    if (connection === "open") {
      connectionStatus = "connected";
      qrCodeBase64 = null;
      console.log("WhatsApp connection successfully opened!");
    }

    if (connection === "close") {
      const shouldReconnect =
        lastDisconnect.error?.output?.statusCode !== DisconnectReason.loggedOut;
      console.log(
        "Connection closed due to:",
        lastDisconnect.error,
        ". Reconnecting:",
        shouldReconnect
      );
      connectionStatus = "disconnected";
      qrCodeBase64 = null;
      if (shouldReconnect) {
        start();
      }
    }
  });
}

// Start the socket connection
start();

// Status endpoint
app.get("/status", (req, res) => {
  res.json({
    status: connectionStatus,
    qr: qrCodeBase64
  });
});

// Endpoint to log out / reset authentication
app.post("/logout", async (req, res) => {
  try {
    if (sock) {
      await sock.logout();
    }
    // Delete auth folder to clean credentials
    const authDir = process.env.WA_AUTH_PATH || path.join(__dirname, "auth_info");
    if (fs.existsSync(authDir)) {
      fs.rmSync(authDir, { recursive: true, force: true });
    }
    res.json({ status: "success", message: "Logged out and auth credentials cleared." });
    // Restart socket to generate new QR
    start();
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Endpoint to send messages with media
app.post("/send", async (req, res) => {
  try {
    if (connectionStatus !== "connected" || !sock) {
      return res.status(400).json({ error: "WhatsApp service is not connected. Scan the QR code first." });
    }

    let { phone, message, imagePath, pdfPath } = req.body;

    if (!phone) {
      return res.status(400).json({ error: "Phone number is required." });
    }

    // Clean phone number (keep digits only)
    phone = phone.replace(/\D/g, "");
    const targetJid = phone + "@s.whatsapp.net";
    console.log(`Sending directly to target JID: ${targetJid} (bypassing onWhatsApp scan to prevent bans)`);

    let sentItems = [];

    // Case 1: Send Image (with message as caption)
    if (imagePath && fs.existsSync(imagePath)) {
      console.log(`Sending image ${imagePath} to ${targetJid}...`);
      await sock.sendMessage(targetJid, {
        image: { url: imagePath },
        caption: message || ""
      });
      sentItems.push("image");

      // Case 2: Send PDF alongside the image (with short delay to avoid overlapping)
      if (pdfPath && fs.existsSync(pdfPath)) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        console.log(`Sending document ${pdfPath} to ${targetJid}...`);
        await sock.sendMessage(targetJid, {
          document: { url: pdfPath },
          mimetype: "application/pdf",
          fileName: path.basename(pdfPath)
        });
        sentItems.push("pdf");
      }
    }
    // Case 3: Send PDF only (with message as caption)
    else if (pdfPath && fs.existsSync(pdfPath)) {
      console.log(`Sending document ${pdfPath} to ${targetJid}...`);
      await sock.sendMessage(targetJid, {
        document: { url: pdfPath },
        mimetype: "application/pdf",
        fileName: path.basename(pdfPath),
        caption: message || ""
      });
      sentItems.push("pdf");
    }
    // Case 4: Text-only message
    else {
      console.log(`Sending text message to ${targetJid}...`);
      await sock.sendMessage(targetJid, { text: message || "" });
      sentItems.push("text");
    }

    res.json({ status: "success", sent: sentItems });
  } catch (e) {
    console.error(`Error sending message to ${req.body.phone}:`, e);
    res.status(500).json({ error: e.message });
  }
});

app.listen(3000, () => console.log("Server running on port 3000"));

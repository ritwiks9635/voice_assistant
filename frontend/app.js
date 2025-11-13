const recordBtn = document.getElementById("recordBtn");
const stopBtn = document.getElementById("stopBtn");
const logDiv = document.getElementById("log");

let mediaRecorder;
let audioChunks = [];
let ws;

//-------------------------------------------------------------
// ✅ Log Helper
//-------------------------------------------------------------
function log(message) {
  const p = document.createElement("p");
  p.textContent = message;
  logDiv.appendChild(p);
  logDiv.scrollTop = logDiv.scrollHeight;
  console.log(message);
}

//-------------------------------------------------------------
// ✅ WebSocket Connection
//-------------------------------------------------------------
function connectWebSocket() {
  ws = new WebSocket("ws://127.0.0.1:8000/ws");

  ws.onopen = () => log("🔗 Connected to backend WebSocket.");
  ws.onclose = () => log("❌ Disconnected from backend.");
  ws.onerror = (err) => log("⚠️ WebSocket error: " + JSON.stringify(err));

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      if (data.text) log("🤖 AI: " + data.text);
      if (data.audio) {
        const audioBlob = base64ToBlob(data.audio, "audio/mpeg");
        const url = URL.createObjectURL(audioBlob);
        const audio = new Audio(url);
        audio.play();
      }
    } catch {
      log("Server: " + event.data);
    }
  };
}

connectWebSocket();

//-------------------------------------------------------------
// ✅ Start Recording
//-------------------------------------------------------------
recordBtn.onclick = async () => {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    alert("🎤 Microphone not supported in this browser.");
    return;
  }

  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder = new MediaRecorder(stream, { mimeType: "audio/webm;codecs=opus" });
    audioChunks = [];

    mediaRecorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) {
        audioChunks.push(event.data);
      }
    };

    mediaRecorder.onstop = async () => {
      if (!audioChunks.length) {
        log("⚠️ No audio data recorded.");
        return;
      }
      const audioBlob = new Blob(audioChunks, { type: "audio/webm" });
      const reader = new FileReader();
      reader.onloadend = () => {
        const base64data = reader.result; // data:audio/webm;base64,...
        log("📤 Sending audio to backend...");
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(base64data);
        } else {
          log("⚠️ WebSocket not open. Reconnecting...");
          connectWebSocket();
          setTimeout(() => ws.send(base64data), 1000);
        }
      };
      reader.readAsDataURL(audioBlob);
    };

    mediaRecorder.start();
    log("🎙️ Recording started...");
    recordBtn.disabled = true;
    stopBtn.disabled = false;
  } catch (err) {
    log("🎤 Mic access error: " + err);
  }
};

//-------------------------------------------------------------
// ✅ Stop Recording
//-------------------------------------------------------------
stopBtn.onclick = () => {
  if (mediaRecorder && mediaRecorder.state === "recording") {
    mediaRecorder.requestData();  // force flush
    mediaRecorder.stop();
    recordBtn.disabled = false;
    stopBtn.disabled = true;
    log("⏹ Recording stopped.");
  } else {
    log("⚠️ Recorder not active.");
  }
};

//-------------------------------------------------------------
// ✅ Utility: Base64 → Blob
//-------------------------------------------------------------
function base64ToBlob(base64, mime) {
  const byteChars = atob(base64);
  const byteNumbers = new Array(byteChars.length);
  for (let i = 0; i < byteChars.length; i++) {
    byteNumbers[i] = byteChars.charCodeAt(i);
  }
  const byteArray = new Uint8Array(byteNumbers);
  return new Blob([byteArray], { type: mime });
}

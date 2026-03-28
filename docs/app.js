/* eslint-disable no-console */
const API_BASE_URL = "https://agora-demo-shn1.onrender.com";

const startBtn = document.getElementById("startBtn");
const endBtn = document.getElementById("endBtn");
const userNameInput = document.getElementById("userName");
const statusText = document.getElementById("statusText");
const logText = document.getElementById("logText");

let rtcClient = null;
let micTrack = null;
let joinedChannel = "";
let localUid = null;
let agentId = null;

function setStatus(text) {
  statusText.textContent = text;
}

function log(message, data) {
  const ts = new Date().toISOString();
  const suffix = data ? ` ${JSON.stringify(data)}` : "";
  logText.textContent += `[${ts}] ${message}${suffix}\n`;
  logText.scrollTop = logText.scrollHeight;
}

function setBusyState(starting) {
  startBtn.disabled = starting;
  userNameInput.disabled = starting;
  endBtn.disabled = !starting;
}

async function postJson(path, body) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      `API ${path} failed (${response.status}): ${JSON.stringify(data)}`
    );
  }
  return data;
}

async function ensureRtcClient() {
  if (rtcClient) return rtcClient;

  rtcClient = AgoraRTC.createClient({ mode: "rtc", codec: "vp8" });
  rtcClient.on("user-published", async (user, mediaType) => {
    if (mediaType !== "audio") return;
    await rtcClient.subscribe(user, mediaType);
    if (user.audioTrack) {
      user.audioTrack.play();
      log("Subscribed and playing remote audio", { uid: user.uid });
    }
  });
  rtcClient.on("user-unpublished", (user) => {
    log("Remote user unpublished", { uid: user.uid });
  });
  rtcClient.on("connection-state-change", (curState, prevState) => {
    log("RTC connection state changed", { prevState, curState });
  });
  return rtcClient;
}

async function startFlow() {
  const userName = userNameInput.value.trim() || "test-user";
  setBusyState(true);
  logText.textContent = "";

  try {
    setStatus("Waking backend (Render cold start can take time)...");
    log("Requesting /session", { userName });
    const session = await postJson("/session", { user_name: userName });
    log("Session created", {
      channelName: session.channelName,
      uid: session.uid,
      expiresAt: session.expiresAt,
    });

    setStatus("Joining RTC channel...");
    const client = await ensureRtcClient();
    joinedChannel = session.channelName;
    localUid = session.uid;
    await client.join(session.appId, session.channelName, session.rtcToken, session.uid);
    log("Joined RTC", { channelName: joinedChannel, uid: localUid });

    setStatus("Requesting microphone permission...");
    micTrack = await AgoraRTC.createMicrophoneAudioTrack();
    await client.publish([micTrack]);
    log("Microphone published");

    setStatus("Starting agent...");
    const startResult = await postJson("/start-agent", {
      channelName: joinedChannel,
      uid: localUid,
    });
    agentId = startResult.agentId || null;
    log("Agent start success", { agentId });
    setStatus("Connected. You can speak now.");
  } catch (error) {
    log("Start flow failed", { error: String(error) });
    setStatus("Failed. Check logs and retry.");
    await endFlow({ silent: true });
    setBusyState(false);
  }
}

async function endFlow(options = { silent: false }) {
  const silent = options.silent === true;
  try {
    if (agentId) {
      try {
        await postJson("/stop-agent", { agentId });
        log("Stop agent request sent", { agentId });
      } catch (error) {
        log("Stop agent request failed (ignored)", { error: String(error) });
      }
    }

    if (rtcClient && micTrack) {
      await rtcClient.unpublish([micTrack]);
    }
    if (micTrack) {
      micTrack.stop();
      micTrack.close();
      micTrack = null;
    }
    if (rtcClient) {
      await rtcClient.leave();
    }
    joinedChannel = "";
    localUid = null;
    agentId = null;
    if (!silent) {
      setStatus("Session ended.");
      log("Left RTC and cleaned up");
    }
  } catch (error) {
    log("End flow cleanup failed", { error: String(error) });
    setStatus("Ended with cleanup warning.");
  } finally {
    setBusyState(false);
  }
}

startBtn.addEventListener("click", startFlow);
endBtn.addEventListener("click", () => endFlow({ silent: false }));

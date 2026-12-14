
const {
  app,
  BrowserWindow,  //desktop window create
  Tray,           //create icon
  Menu,            // create menu
  globalShortcut,  // create the  shortcut  
  nativeImage,
  dialog,
} = require("electron");

const { spawn, execSync } = require("child_process");
const http = require("http");
const path = require("path");
const fs = require("fs");

const BACKEND_URL = "http://127.0.0.1:8000/health";

let mainWindow = null;
let floatingWindow = null;
let tray = null;
let backendProcess = null;
let isQuitting = false;

// Locate the packaged Python backend
function getBackendExePath() {
  if (app.isPackaged) {
    return path.join(
      process.resourcesPath,
      "backend",
      "rag-backend",
      "rag-backend.exe"
    );
  }

  return path.join(
    __dirname,
    "backend",
    "rag-backend",
    "rag-backend.exe"
  );
}

// Locate the React production build
function getFrontendIndexPath() {
  if (app.isPackaged) {
    return path.join(
      process.resourcesPath,
      "frontend",
      "index.html"
    );
  }

  return path.join(
    __dirname,
    "..",
    "frontend",
    "dist",
    "index.html"
  );
}

// Check whether FastAPI backend is responding
function checkHealth() {
  return new Promise((resolve) => {
    const req = http.get(BACKEND_URL, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });

    req.on("error", () => resolve(false));

    req.setTimeout(1000, () => {
      req.destroy();
      resolve(false);
    });
  });
}

// Wait until backend becomes available
async function waitForBackend(timeoutMs = 30000) {
  const start = Date.now();

  while (Date.now() - start < timeoutMs) {
    if (await checkHealth()) return true;

    await new Promise((resolve) => setTimeout(resolve, 500));
  }

  return false;
}

// Start the Python backend
async function startBackend() {
  if (await checkHealth()) return true;

  const exePath = getBackendExePath();

  if (!fs.existsSync(exePath)) {
    dialog.showErrorBox(
      "Backend Missing",
      `Could not find:\n${exePath}`
    );
    return false;
  }

  backendProcess = spawn(exePath, [], {
    cwd: path.dirname(exePath),
    windowsHide: true,
    stdio: "ignore",
  });

  backendProcess.on("error", (error) => {
    console.error("Backend startup error:", error);
    backendProcess = null;
  });

  backendProcess.on("exit", (code) => {
    console.log("Backend exited:", code);
    backendProcess = null;
  });

  return waitForBackend();
}

// Stop the Python backend
function stopBackend() {
  if (!backendProcess || !backendProcess.pid) return;

  try {
    if (process.platform === "win32") {
      execSync(
        `taskkill /pid ${backendProcess.pid} /T /F`,
        { stdio: "ignore" }
      );
    } else {
      backendProcess.kill("SIGTERM");
    }
  } catch {
    // Process may already have exited
  }

  backendProcess = null;
}

// Create the main dashboard window
function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    title: "PDF RAG Chatbot",
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.loadFile(getFrontendIndexPath());

  mainWindow.on("close", (event) => {
    if (!isQuitting) {
      event.preventDefault();
      mainWindow.hide();
    }
  });

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

// Create the floating chatbot window
function createFloatingWindow() {
  floatingWindow = new BrowserWindow({
    width: 420,
    height: 620,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: true,
    show: false,
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  floatingWindow.loadFile(getFrontendIndexPath(), {
    query: { mode: "floating" },
  });

  floatingWindow.on("close", (event) => {
    if (!isQuitting) {
      event.preventDefault();
      floatingWindow.hide();
    }
  });

  floatingWindow.on("closed", () => {
    floatingWindow = null;
  });
}

// Show or hide floating chat
function toggleFloatingWindow() {
  if (!floatingWindow) return;

  if (floatingWindow.isVisible()) {
    floatingWindow.hide();
  } else {
    floatingWindow.show();
    floatingWindow.focus();
  }
}

// Create system tray
function createTray() {
  const icon = nativeImage.createEmpty();

  tray = new Tray(icon);
  tray.setToolTip("PDF RAG Chatbot");

  const contextMenu = Menu.buildFromTemplate([
    {
      label: "Open Dashboard",
      click: () => {
        if (mainWindow) {
          mainWindow.show();
          mainWindow.focus();
        }
      },
    },
    {
      label: "Toggle Floating Chat (Ctrl+Shift+Space)",
      click: toggleFloatingWindow,
    },
    { type: "separator" },
    {
      label: "Quit",
      click: () => {
        isQuitting = true;
        app.quit();
      },
    },
  ]);

  tray.setContextMenu(contextMenu);

  tray.on("double-click", () => {
    if (mainWindow) {
      mainWindow.show();
      mainWindow.focus();
    }
  });
}

// Application startup
app.whenReady().then(async () => {
  const ready = await startBackend();  // start the  backend 

  if (!ready) {
    dialog.showErrorBox(
      "Startup Failed",
      "Local backend did not respond on port 8000."
    );

    app.quit();
    return;
  }

  createMainWindow();
  createFloatingWindow();
  createTray();

  globalShortcut.register(
    "CommandOrControl+Shift+Space",
    toggleFloatingWindow
  );
});

// Application shutdown
app.on("before-quit", () => {
  isQuitting = true;
  globalShortcut.unregisterAll();
  stopBackend();
});

// Keep application running in system tray
app.on("window-all-closed", () => {
  // Do not quit automatically
});

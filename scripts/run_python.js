const fs = require('fs');
const path = require('path');
const { spawn, spawnSync } = require('child_process');

const rootDir = path.resolve(__dirname, '..');
const mode = process.argv[2] || 'dev';

function getCandidatePythons() {
  const candidates = [];
  const isWin = process.platform === 'win32';

  if (isWin) {
    candidates.push(path.join(rootDir, '.venv', 'Scripts', 'python.exe'));
    if (process.env.LOCALAPPDATA) {
      candidates.push(path.join(process.env.LOCALAPPDATA, 'Python', 'bin', 'python.exe'));
    }
    candidates.push('python');
    candidates.push('py');
  } else {
    candidates.push(path.join(rootDir, '.venv', 'bin', 'python'));
    candidates.push('python3');
    candidates.push('python');
  }
  return candidates;
}

function canRun(cmd, args) {
  const res = spawnSync(cmd, args, { stdio: 'ignore', windowsHide: true });
  return !res.error && res.status === 0;
}

function findPython() {
  const candidates = getCandidatePythons();
  let fallbackPython = null;

  for (const candidate of candidates) {
    if (candidate.includes(path.sep) && !fs.existsSync(candidate)) {
      continue;
    }
    if (!canRun(candidate, ['--version'])) {
      continue;
    }
    if (!fallbackPython) {
      fallbackPython = candidate;
    }
    if (canRun(candidate, ['-c', 'import flask, flask_sqlalchemy'])) {
      return { cmd: candidate, hasDeps: true };
    }
  }

  return fallbackPython ? { cmd: fallbackPython, hasDeps: false } : null;
}

const found = findPython();
if (!found) {
  console.error('[ERROR] No working Python installation was found.');
  console.error('Install Python 3.10+ from https://www.python.org/ and run: pip install -r requirements.txt');
  process.exit(1);
}

if (!found.hasDeps) {
  console.log(`[INFO] Installing dependencies using ${found.cmd}...`);
  const install = spawnSync(found.cmd, ['-m', 'pip', 'install', '-r', 'requirements.txt'], {
    cwd: rootDir,
    stdio: 'inherit',
  });
  if (install.status !== 0) {
    process.exit(install.status || 1);
  }
}

const env = { ...process.env };
let args;

if (mode === 'test') {
  args = ['-m', 'unittest', 'discover', '-s', 'tests', '-v'];
} else {
  if (mode === 'start') {
    env.FLASK_DEBUG = env.FLASK_DEBUG || 'False';
  } else {
    env.FLASK_DEBUG = env.FLASK_DEBUG || 'True';
  }
  env.HOST = env.HOST || '127.0.0.1';
  env.PORT = env.PORT || '5000';
  args = ['app.py'];
}

const child = spawn(found.cmd, args, {
  cwd: rootDir,
  env,
  stdio: 'inherit',
});

child.on('exit', (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
  } else {
    process.exit(code ?? 0);
  }
});

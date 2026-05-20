const paragraphEl = document.getElementById('paragraph');
const typingInput = document.getElementById('typingInput');
const difficultySelect = document.getElementById('difficultySelect');
const newParagraphBtn = document.getElementById('newParagraphBtn');
const darkModeToggle = document.getElementById('darkModeToggle');
const wpmValue = document.getElementById('wpmValue');
const accuracyValue = document.getElementById('accuracyValue');
const timeValue = document.getElementById('timeValue');
const progressValue = document.getElementById('progressValue');
const playerNameInput = document.getElementById('playerNameInput');
const submitScoreBtn = document.getElementById('submitScoreBtn');
const scoreMessage = document.getElementById('scoreMessage');
const toggleRaceBtn = document.getElementById('toggleRaceBtn');
const racePanel = document.getElementById('racePanel');
const newRaceBtn = document.getElementById('newRaceBtn');
const player1Input = document.getElementById('player1Input');
const player2Input = document.getElementById('player2Input');
const player1Stats = document.getElementById('player1Stats');
const player2Stats = document.getElementById('player2Stats');
const player1Progress = document.getElementById('player1Progress');
const player2Progress = document.getElementById('player2Progress');
const player1Finish = document.getElementById('player1Finish');
const player2Finish = document.getElementById('player2Finish');
const raceMessage = document.getElementById('raceMessage');
const leaderboardBody = document.getElementById('leaderboardBody');

let paragraphText = '';
let paragraphChars = [];
let startTime = null;
let timerInterval = null;
let soundEnabled = true;
let raceActive = false;

const raceState = {
  player1: createPlayerState('Player 1'),
  player2: createPlayerState('Player 2'),
  winner: null,
};

function createPlayerState(name) {
  return {
    name,
    text: '',
    started: false,
    startTime: null,
    elapsed: 0,
    finished: false,
    wpm: 0,
    accuracy: 100,
    errors: 0,
  };
}

async function fetchParagraph() {
  const level = difficultySelect.value;
  const response = await fetch(`/api/paragraph?level=${level}`);
  const data = await response.json();
  paragraphText = data.paragraph;
  renderParagraph();
  resetPractice();
}

function renderParagraph() {
  paragraphChars = paragraphText.split('');
  paragraphEl.innerHTML = paragraphChars
    .map(char => `<span>${char === ' ' ? '&nbsp;' : char}</span>`)
    .join('');
}

function resetPractice() {
  clearInterval(timerInterval);
  startTime = null;
  typingInput.value = '';
  updateStats(0, 100, 0, 0);
  highlightParagraph(0);
  scoreMessage.textContent = '';
  typingInput.disabled = false;
}

function updateStats(wpm, accuracy, elapsed, progress) {
  wpmValue.textContent = Math.round(wpm);
  accuracyValue.textContent = `${Math.round(accuracy)}%`;
  timeValue.textContent = `${elapsed.toFixed(1)}s`;
  progressValue.textContent = `${Math.round(progress)}%`;
}

function startPracticeTimer() {
  if (startTime) return;
  startTime = Date.now();
  timerInterval = setInterval(() => {
    const elapsed = (Date.now() - startTime) / 1000;
    const typed = typingInput.value.length;
    const correctChars = getCorrectChars(typed);
    const wpm = elapsed > 0 ? (correctChars / 5) / (elapsed / 60) : 0;
    const accuracy = typed ? (correctChars / typed) * 100 : 100;
    const progress = paragraphChars.length ? (typed / paragraphChars.length) * 100 : 0;
    updateStats(wpm, accuracy, elapsed, Math.min(progress, 100));
  }, 100);
}

function handlePracticeInput() {
  if (!paragraphText) return;
  if (!startTime) {
    startPracticeTimer();
    playSound('start');
  }
  const typed = typingInput.value;
  const correctChars = getCorrectChars(typed.length);
  const errors = Math.max(0, typed.length - correctChars);
  const elapsed = (Date.now() - startTime) / 1000;
  const wpm = elapsed > 0 ? (correctChars / 5) / (elapsed / 60) : 0;
  const accuracy = typed.length ? (correctChars / typed.length) * 100 : 100;
  const progress = paragraphChars.length ? (typed.length / paragraphChars.length) * 100 : 0;
  updateStats(wpm, accuracy, elapsed, Math.min(progress, 100));
  highlightParagraph(typed.length, typed);
  if (typed.length >= paragraphChars.length) {
    finishPractice(correctChars, typed.length, elapsed);
  }
}

function getCorrectChars(length) {
  const typed = typingInput.value;
  let correct = 0;
  for (let i = 0; i < length && i < paragraphChars.length; i += 1) {
    if (typed[i] === paragraphChars[i]) correct += 1;
  }
  return correct;
}

function highlightParagraph(cursor = 0, typed = '') {
  const spans = paragraphEl.querySelectorAll('span');
  spans.forEach((span, index) => {
    span.className = '';
    if (index === cursor) {
      span.classList.add('current');
    }
    if (typed[index] !== undefined) {
      if (typed[index] === paragraphChars[index]) {
        span.classList.add('correct');
      } else {
        span.classList.add('incorrect');
      }
    }
  });
}

function finishPractice(correctChars, totalChars, elapsed) {
  clearInterval(timerInterval);
  const wpm = elapsed > 0 ? (correctChars / 5) / (elapsed / 60) : 0;
  const accuracy = totalChars ? (correctChars / totalChars) * 100 : 100;
  updateStats(wpm, accuracy, elapsed, 100);
  typingInput.disabled = true;
  scoreMessage.textContent = `Finished! WPM: ${Math.round(wpm)}, Accuracy: ${Math.round(accuracy)}%`;
  playSound('finish');
}

async function submitScore() {
  if (!paragraphText) return;
  const name = playerNameInput.value.trim() || 'Anonymous';
  const wpm = parseFloat(wpmValue.textContent) || 0;
  const accuracy = parseFloat(accuracyValue.textContent) || 0;
  const time = parseFloat(timeValue.textContent) || 0;
  const mode = raceActive ? 'race' : 'practice';
  const response = await fetch('/api/leaderboard', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, wpm, accuracy, time, mode }),
  });
  if (response.ok) {
    scoreMessage.textContent = 'Score submitted to the leaderboard!';
    loadLeaderboard();
  } else {
    scoreMessage.textContent = 'Unable to submit score right now.';
  }
}

async function loadLeaderboard() {
  const response = await fetch('/api/leaderboard');
  const data = await response.json();
  leaderboardBody.innerHTML = data.scores
    .map(item => `
      <tr>
        <td>${item.name}</td>
        <td>${item.wpm}</td>
        <td>${item.accuracy}%</td>
        <td>${item.time}s</td>
        <td>${item.mode}</td>
      </tr>
    `)
    .join('');
}

function setDarkMode(enabled) {
  document.body.classList.toggle('dark', enabled);
  localStorage.setItem('typingTesterDarkMode', enabled ? '1' : '0');
}

function loadDarkModePreference() {
  const saved = localStorage.getItem('typingTesterDarkMode');
  const enabled = saved === '1';
  darkModeToggle.checked = enabled;
  setDarkMode(enabled);
}

function playSound(type) {
  if (!soundEnabled || !window.AudioContext) return;
  const ctx = new window.AudioContext();
  const oscillator = ctx.createOscillator();
  const gain = ctx.createGain();
  oscillator.connect(gain);
  gain.connect(ctx.destination);
  oscillator.type = 'sine';

  if (type === 'error') {
    oscillator.frequency.value = 180;
    gain.gain.value = 0.08;
  } else if (type === 'start') {
    oscillator.frequency.value = 520;
    gain.gain.value = 0.09;
  } else {
    oscillator.frequency.value = 320;
    gain.gain.value = 0.08;
  }

  oscillator.start();
  oscillator.stop(ctx.currentTime + 0.08);
}

function toggleRaceArea() {
  raceActive = !raceActive;
  racePanel.classList.toggle('hidden', !raceActive);
  toggleRaceBtn.textContent = raceActive ? 'Hide race' : 'Multiplayer race';
  if (raceActive) {
    startFreshRace();
  }
}

function startFreshRace() {
  fetchParagraph();
  raceState.winner = null;
  raceState.player1 = createPlayerState('Player 1');
  raceState.player2 = createPlayerState('Player 2');
  player1Input.value = '';
  player2Input.value = '';
  player1Finish.textContent = '';
  player2Finish.textContent = '';
  raceMessage.textContent = 'Ready to race! Begin typing to start each player.';
  enableRaceInputs(true);
  refreshRaceUI('player1');
  refreshRaceUI('player2');
}

function enableRaceInputs(enabled) {
  player1Input.disabled = !enabled;
  player2Input.disabled = !enabled;
}

function handleRaceInput(playerKey) {
  const state = raceState[playerKey];
  const inputEl = playerKey === 'player1' ? player1Input : player2Input;
  const statsEl = playerKey === 'player1' ? player1Stats : player2Stats;
  const progressEl = playerKey === 'player1' ? player1Progress : player2Progress;
  const finishEl = playerKey === 'player1' ? player1Finish : player2Finish;

  if (!state.started) {
    state.started = true;
    state.startTime = Date.now();
    playSound('start');
  }
  if (state.finished) return;

  state.text = inputEl.value;
  state.errors = countErrors(state.text);
  state.elapsed = (Date.now() - state.startTime) / 1000;
  state.wpm = state.elapsed > 0 ? (getCharacterAccuracy(state.text) / 5) / (state.elapsed / 60) : 0;
  state.accuracy = state.text.length ? ((state.text.length - state.errors) / state.text.length) * 100 : 100;
  const progress = paragraphChars.length ? (Math.min(state.text.length, paragraphChars.length) / paragraphChars.length) * 100 : 0;
  statsEl.textContent = `WPM: ${Math.round(state.wpm)} • Accuracy: ${Math.round(state.accuracy)}% • Time: ${state.elapsed.toFixed(1)}s`;
  progressEl.style.width = `${Math.min(progress, 100)}%`;
  finishEl.textContent = '';

  if (state.text.length >= paragraphChars.length) {
    state.finished = true;
    finishEl.textContent = `Finished in ${state.elapsed.toFixed(1)}s!`;
    playSound('finish');
    checkRaceWinner();
    maybeStoreRaceResult(playerKey);
  }
}

function refreshRaceUI(playerKey) {
  const state = raceState[playerKey];
  const inputEl = playerKey === 'player1' ? player1Input : player2Input;
  const statsEl = playerKey === 'player1' ? player1Stats : player2Stats;
  const progressEl = playerKey === 'player1' ? player1Progress : player2Progress;
  statsEl.textContent = `WPM: ${Math.round(state.wpm)} • Accuracy: ${Math.round(state.accuracy)}% • Time: ${state.elapsed.toFixed(1)}s`;
  progressEl.style.width = '0%';
  inputEl.value = '';
}

function countErrors(currentText) {
  let errors = 0;
  for (let i = 0; i < currentText.length; i += 1) {
    if (currentText[i] !== paragraphChars[i]) errors += 1;
  }
  return errors;
}

function getCharacterAccuracy(text) {
  let correct = 0;
  for (let i = 0; i < text.length; i += 1) {
    if (text[i] === paragraphChars[i]) correct += 1;
  }
  return correct;
}

function checkRaceWinner() {
  const finishedPlayers = ['player1', 'player2'].filter(key => raceState[key].finished);
  if (!finishedPlayers.length) return;
  const best = finishedPlayers.reduce((winner, key) => {
    if (!winner) return key;
    return raceState[key].elapsed < raceState[winner].elapsed ? key : winner;
  }, null);
  if (best && !raceState.winner) {
    raceState.winner = best;
    raceMessage.textContent = `${raceState[best].name} wins the race!`;
  }
}

function maybeStoreRaceResult(playerKey) {
  const state = raceState[playerKey];
  if (state.finished && !state.saved) {
    state.saved = true;
  }
}

newParagraphBtn.addEventListener('click', fetchParagraph);
difficultySelect.addEventListener('change', fetchParagraph);
typingInput.addEventListener('input', handlePracticeInput);
darkModeToggle.addEventListener('change', () => setDarkMode(darkModeToggle.checked));
submitScoreBtn.addEventListener('click', submitScore);
toggleRaceBtn.addEventListener('click', toggleRaceArea);
newRaceBtn.addEventListener('click', startFreshRace);
player1Input.addEventListener('input', () => handleRaceInput('player1'));
player2Input.addEventListener('input', () => handleRaceInput('player2'));

loadDarkModePreference();
fetchParagraph();
loadLeaderboard();

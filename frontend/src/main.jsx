import React from 'react';
import { createRoot } from 'react-dom/client';

import App from './App.jsx';
import { migrateLegacyTabSession } from './api.js';
import { initializeTabSession } from './tabSession.js';
import './styles.css';

async function start() {
  await initializeTabSession();
  await migrateLegacyTabSession();
  createRoot(document.getElementById('root')).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>,
  );
}

void start();

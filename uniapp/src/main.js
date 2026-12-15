import { createSSRApp } from 'vue';
import App from './App.vue';
import './styles/common.css';
import './styles/icons.css';

export function createApp() {
  const app = createSSRApp(App);
  return { app };
}

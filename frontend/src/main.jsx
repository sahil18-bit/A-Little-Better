import { createRoot } from 'react-dom/client'
import App from './App'
import { Landing, Login } from './Public'
import './theme.css'
import './motion.css'
createRoot(document.getElementById('root')).render(location.pathname === '/' ? <Landing /> : location.pathname === '/login' ? <Login /> : <App />)

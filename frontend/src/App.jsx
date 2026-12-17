import { Navigate, Route, Routes } from 'react-router-dom'
import AgentLogs from './pages/AgentLogs'
import ConversationDetail from './pages/ConversationDetail'
import Home from './pages/Home'
import Login from './pages/Login'
import OrderDetail from './pages/OrderDetail'
import Orders from './pages/Orders'
import Signup from './pages/Signup'
import './App.css'
import './activity.css'

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/login" replace />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/home" element={<Home />} />
      <Route path="/agent-logs" element={<AgentLogs />} />
      <Route path="/agent-logs/:id" element={<ConversationDetail />} />
      <Route path="/orders" element={<Orders />} />
      <Route path="/orders/:id" element={<OrderDetail />} />
    </Routes>
  )
}

export default App

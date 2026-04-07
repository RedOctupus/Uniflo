import { BrowserRouter as Router, Routes, Route, Navigate } from "react-router-dom";
import Sidebar from "./components/MyComponent/Sidebar";
import ChatPage from "./components/MyComponent/ChatPage";
import DialogPage from "./components/MyComponent/DialogPage";
import MyAppPage from "./components/MyComponent/MyAppPage";
import MarketPage from "./components/MyComponent/MarketPage";
import TrackingAuditPage from "./components/MyComponent/TrackingAuditPage";
import SettingsPage from "./components/MyComponent/SettingsPage";
import BackendRunPage from "./components/MyComponent/BackendRunPage";
import LibraryPage from "./components/MyComponent/LibraryPage";
import { FeedbackProvider } from "./components/MyComponent/FeedbackContext";

export function App() {
  return (
    <FeedbackProvider>
      <Router>
        <div className="app-container">
          <Sidebar />
          <main className="main-content">
            <Routes>
              <Route path="/" element={<Navigate to="/market" replace />} />
              <Route path="/market" element={<MarketPage />} />
              <Route path="/dialog" element={<DialogPage />} />
              <Route path="/library" element={<LibraryPage />} />
              <Route path="/library/my-app" element={<MyAppPage />} />
              <Route path="/backend-run" element={<BackendRunPage />} />
              <Route path="/tracking" element={<TrackingAuditPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="/chat" element={<ChatPage />} />
            </Routes>
          </main>
        </div>
      </Router>
    </FeedbackProvider>
  );
}

import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";

import LoginPage from "./pages/LoginPage";
import RegistrarPage from "./pages/RegistrarPage";
import EsqueciSenhaPage from "./pages/EsqueciSenhaPage";
import RedefinirSenhaPage from "./pages/RedefinirSenhaPage";
import ConfirmarEmailPage from "./pages/ConfirmarEmailPage";
import ReenviarConfirmacaoPage from "./pages/ReenviarConfirmacaoPage";
import DashboardPage from "./pages/DashboardPage";
import PacientesPage from "./pages/PacientesPage";
import PacienteFormPage from "./pages/PacienteFormPage";
import PacienteFichaPage from "./pages/PacienteFichaPage";
import HistoricoPage from "./pages/HistoricoPage";
import DiagnosticoDetalhePage from "./pages/DiagnosticoDetalhePage";
import EstatisticasPage from "./pages/EstatisticasPage";
import AppLayout from "./components/AppLayout";

function RotaProtegida({ children }) {
  const { usuario, carregando } = useAuth();
  if (carregando) return null;
  if (!usuario) return <Navigate to="/login" replace />;
  return children;
}

function RotaPublica({ children }) {
  const { usuario, carregando } = useAuth();
  if (carregando) return null;
  if (usuario) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<RotaPublica><LoginPage /></RotaPublica>} />
          <Route path="/registrar" element={<RotaPublica><RegistrarPage /></RotaPublica>} />
          <Route path="/esqueci-senha" element={<RotaPublica><EsqueciSenhaPage /></RotaPublica>} />
          <Route path="/redefinir-senha" element={<RotaPublica><RedefinirSenhaPage /></RotaPublica>} />
          <Route path="/confirmar-email" element={<RotaPublica><ConfirmarEmailPage /></RotaPublica>} />
          <Route path="/reenviar-confirmacao" element={<RotaPublica><ReenviarConfirmacaoPage /></RotaPublica>} />

          <Route
            path="/"
            element={
              <RotaProtegida>
                <AppLayout />
              </RotaProtegida>
            }
          >
            <Route index element={<DashboardPage />} />
            <Route path="pacientes" element={<PacientesPage />} />
            <Route path="pacientes/novo" element={<PacienteFormPage />} />
            <Route path="pacientes/:id/editar" element={<PacienteFormPage />} />
            <Route path="pacientes/:id" element={<PacienteFichaPage />} />
            <Route path="historico" element={<HistoricoPage />} />
            <Route path="historico/:id" element={<DiagnosticoDetalhePage />} />
            <Route path="estatisticas" element={<EstatisticasPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

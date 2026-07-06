import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: API_BASE_URL,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("meddiag_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("meddiag_token");
      localStorage.removeItem("meddiag_usuario");
      if (!window.location.pathname.startsWith("/login") && !window.location.pathname.startsWith("/registrar")) {
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  }
);

export function extrairErro(error, fallback = "Ocorreu um erro. Tente novamente.") {
  return error?.response?.data?.detail || fallback;
}

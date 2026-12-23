
import axios from "axios";

const api = axios.create({
  baseURL: "/",
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Add request information
api.interceptors.request.use(
  (config) => {
    return config;
  },
  (error) => Promise.reject(error)
);

// Handle server errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response) {
      console.error(
        "SmartCloud API Error:",
        error.response.status,
        error.response.data
      );
    } else {
      console.error("SmartCloud Connection Error:", error.message);
    }

    return Promise.reject(error);
  }
);

// Dashboard
export const dashboardAPI = {
  get: () => api.get("/api/dashboard"),
};

// Load Balancer
export const loadBalancerAPI = {
  getPolicy: () => api.get("/api/load-balancer/policy"),

  updatePolicy: (policy) =>
    api.put("/api/load-balancer/policy", { policy }),
};

// Server Instances
export const instancesAPI = {
  getAll: () => api.get("/api/instances"),

  add: (instance) =>
    api.post("/api/instances", instance),

  delete: (serverId) =>
    api.delete(`/api/instances/${encodeURIComponent(serverId)}`),
};

// Auto Scaling
export const autoscalingAPI = {
  get: () => api.get("/api/autoscaling"),
};

// Cloud Bursting
export const burstingAPI = {
  get: () => api.get("/api/bursting"),
};

// Health Monitoring
export const healthAPI = {
  get: () => api.get("/api/health"),
};

// Rolling Updates
export const rollingAPI = {
  get: () => api.get("/api/rolling-updates"),
};

// Load Testing
export const loadTestingAPI = {
  get: () => api.get("/api/load-testing"),

  run: (testConfig) =>
    api.post("/api/load-testing", testConfig),
};

// Analytics
export const analyticsAPI = {
  get: (limit = 100) =>
    api.get("/api/analytics", {
      params: { limit },
    }),
};

// Cost Management
export const costsAPI = {
  get: () => api.get("/api/costs"),
};

// Budget Management
export const budgetAPI = {
  get: () => api.get("/api/budget"),

  updateSpending: (amount) =>
    api.post("/api/budget", { amount }),
};

// Settings
export const settingsAPI = {
  get: () => api.get("/api/settings"),

  updateSection: (section, values) =>
    api.put("/api/settings", {
      section,
      values,
    }),
};

// Backend connection
export const checkBackendConnection = async () => {
  try {
    const response = await api.get("/lb-health", {
      timeout: 5000,
    });

    return response.status === 200;
  } catch {
    return false;
  }
};

export default api;

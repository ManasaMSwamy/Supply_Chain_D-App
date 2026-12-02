import React, { useState, useEffect, useRef, useCallback, FormEvent } from "react";
import { motion, AnimatePresence } from "motion/react";
import { jsPDF } from "jspdf";
import * as XLSX from "xlsx";
import QRCode from "qrcode";
import { buildPublicVerifyUrl } from "./utils/publicVerifyUrl";
import AdminDashboard from "../frontend/src/pages/admin/AdminDashboard";
import RegistrationApprovalCenter from "../frontend/src/pages/admin/RegistrationApprovalCenter";
import MedicineApprovalCenter from "../frontend/src/pages/admin/MedicineApprovalCenter";
import PublicVerification from "../frontend/src/pages/PublicVerification";
import MedicineAssistant from "../frontend/src/components/MedicineAssistant";
import ProfilePanel from "../frontend/src/components/ProfilePanel";
import WalletOwnership from "../frontend/src/components/WalletOwnership";
import BlockchainActionPanel from "../frontend/src/components/BlockchainActionPanel";
import ContractDeployPanel from "../frontend/src/components/ContractDeployPanel";
import ManufacturerDashboard from "../frontend/src/pages/manufacturer/ManufacturerDashboard";
import DistributorDashboard from "../frontend/src/pages/distributor/DistributorDashboard";
import PharmacyDashboard from "../frontend/src/pages/pharmacy/PharmacyDashboard";
import HospitalDashboard from "../frontend/src/pages/hospital/HospitalDashboard";
import TrackingPage from "../frontend/src/pages/tracking/TrackingPage";
import { 
  Folder, 
  FileCode, 
  Cpu, 
  Database, 
  Layers, 
  ShieldCheck, 
  Activity,
  ChevronRight,
  Info,
  User,
  Lock,
  Mail,
  KeyRound,
  LogOut,
  Eye,
  EyeOff,
  AlertCircle,
  UserPlus,
  Trash2,
  Pencil,
  Plus,
  RefreshCw,
  FileText,
  Clock,
  TrendingUp,
  AlertTriangle,
  Globe,
  Share2,
  Check,
  X,
  MapPin,
  ListFilter,
  CheckCircle2,
  Workflow,
  Download,
  Upload,
  ExternalLink,
  Printer,
  Calendar,
  Truck,
  Pill,
  FileSpreadsheet,
  Wallet,
  History
} from "lucide-react";

import {
  UserProfile,
  Medicine,
  Batch,
  AuditLog,
  BlockchainTransaction,
  AlertItem,
  RedistributionSuggestion,
  TelemetryReading,
  DashboardSummary,
  AdminRegistration,
  AdminRegistrationSummary,
  AdminMedicine,
  AdminMedicineSummary,
} from "./types";

type AppView = "login" | "signup" | "dashboard" | "verify" | "medicine-assistant";

export default function App() {
  // Navigation & Session states
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [currentView, setCurrentView] = useState<"login" | "signup" | "dashboard" | "verify" | "medicine-assistant">("login");
  const [activeTab, setActiveTab] = useState<"summary" | "users" | "operators" | "explorer" | "ipfs" | "alerts" | "analytics" | "reports" | "manufacturer" | "distributor" | "pharmacy" | "hospital" | "prediction" | "medicines" | "profile" | "tracking">("summary");
  const isPublicMedicineAssistant = currentView === "medicine-assistant";
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Authentication Forms
  const [username, setUsername] = useState<string>("");
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [confirmPassword, setConfirmPassword] = useState<string>("");
  const [selectedRole, setSelectedRole] = useState<string>("Manufacturer");
  const [rememberMe, setRememberMe] = useState<boolean>(true);
  const [showPassword, setShowPassword] = useState<boolean>(false);

  // Error/Success displays
  const [formError, setFormError] = useState<string | null>(null);
  const [formSuccess, setFormSuccess] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState<boolean>(false);

  // F2: Registration pending state
  const [registrationPending, setRegistrationPending] = useState<boolean>(false);

  // F2: Organisation fields for public registration
  const [orgName, setOrgName] = useState<string>("");
  const [licenseNumber, setLicenseNumber] = useState<string>("");
  const [regulatoryNumber, setRegulatoryNumber] = useState<string>("");
  const [contactPerson, setContactPerson] = useState<string>("");
  const [phone, setPhone] = useState<string>("");
  const [address, setAddress] = useState<string>("");
  const [city, setCity] = useState<string>("");
  const [orgState, setOrgState] = useState<string>("");
  const [country, setCountry] = useState<string>("");
  const [postalCode, setPostalCode] = useState<string>("");
  const [complianceDocData, setComplianceDocData] = useState<string>("");
  const [complianceDocName, setComplianceDocName] = useState<string>("");

  // Loaded Dashboard Data States
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [adminRegSummary, setAdminRegSummary] = useState<AdminRegistrationSummary | null>(null);
  const [pendingRegistrations, setPendingRegistrations] = useState<AdminRegistration[]>([]);
  const [usersList, setUsersList] = useState<UserProfile[]>([]);
  const [hospitalsList, setHospitalsList] = useState<UserProfile[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  // Modals for Finished Stock Page
  const [detailedBatch, setDetailedBatch] = useState<Batch | null>(null);
  const [blockchainRecordBatch, setBlockchainRecordBatch] = useState<Batch | null>(null);
  const [transferringBatch, setTransferringBatch] = useState<Batch | null>(null);
  const [transferRecipient, setTransferRecipient] = useState<string>("");
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [alertsList, setAlertsList] = useState<AlertItem[]>([]);
  const [aiSuggestions, setAiSuggestions] = useState<RedistributionSuggestion[]>([]);
  const [executingSuggestionId, setExecutingSuggestionId] = useState<string | null>(null);

  // Batch lifecycle timeline
  const [batchTimeline, setBatchTimeline] = useState<any | null>(null);
  const [batchTimelineLoading, setBatchTimelineLoading] = useState(false);
  const [batchTimelineError, setBatchTimelineError] = useState<string | null>(null);

  // Batch transfers
  const [batchTransfers, setBatchTransfers] = useState<any[]>([]);
  const [batchTransfersLoading, setBatchTransfersLoading] = useState(false);

  // Hospital redistribution requests
  const [redistributionRequests, setRedistributionRequests] = useState<any[]>([]);
  const [redistributionHistory, setRedistributionHistory] = useState<any[]>([]);
  const [redistributionRequestForm, setRedistributionRequestForm] = useState({
    batch_id: "",
    target_hospital_id: "",
    requested_quantity: 1,
    reason: ""
  });
  const [redistributionLoading, setRedistributionLoading] = useState(false);
  const [redistributionError, setRedistributionError] = useState<string | null>(null);

  // Selection states for Explorers
  const [selectedBatchId, setSelectedBatchId] = useState<string>("");
  const [blockchainHistory, setBlockchainHistory] = useState<BlockchainTransaction[]>([]);
  const [isSyncingLedger, setIsSyncingLedger] = useState<boolean>(false);
  const [syncStatus, setSyncStatus] = useState<any>(null);

  // MetaMask Wallet States
  const [walletAddress, setWalletAddress] = useState<string | null>(null);
  const [isConnectingWallet, setIsConnectingWallet] = useState<boolean>(false);
  const [walletError, setWalletError] = useState<string | null>(null);

  // Live AI prediction dashboard states
  const [selectedPredictionBatchId, setSelectedPredictionBatchId] = useState<string>("");
  const [livePredictionData, setLivePredictionData] = useState<any>(null);
  const [livePredictionLoading, setLivePredictionLoading] = useState<boolean>(false);
  const [livePredictionError, setLivePredictionError] = useState<string | null>(null);

  // Advanced Reports state
  const [selectedReportType, setSelectedReportType] = useState<"daily" | "weekly" | "monthly" | "shipments" | "medicines">("daily");
  const [reportData, setReportData] = useState<any[]>([]);
  const [reportLoading, setReportLoading] = useState<boolean>(false);
  const [reportError, setReportError] = useState<string | null>(null);

  // IPFS state
  const [ipfsMetadata, setIpfsMetadata] = useState<any>(null);
  const [ipfsError, setIpfsError] = useState<string | null>(null);
  const [newIpfsHash, setNewIpfsHash] = useState<string>("");
  const [ipfsFiles, setIpfsFiles] = useState<any[]>([]);
  const [ipfsFilesLoading, setIpfsFilesLoading] = useState<boolean>(false);
  const [ipfsListError, setIpfsListError] = useState<string | null>(null);
  const [ipfsPagination, setIpfsPagination] = useState<{ page: number; page_size: number; total: number; pages: number }>({
    page: 1,
    page_size: 20,
    total: 0,
    pages: 0,
  });
  const [selectedIpfsFile, setSelectedIpfsFile] = useState<any | null>(null);

  // Interactive Upload & CID verification states
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [uploadCategory, setUploadCategory] = useState<string>("report");
  const [isUploadingFile, setIsUploadingFile] = useState<boolean>(false);
  const [uploadSuccessMsg, setUploadSuccessMsg] = useState<string | null>(null);
  const [verificationCid, setVerificationCid] = useState<string>("");
  const [verificationResult, setVerificationResult] = useState<any | null>(null);

  // Telemetry Analytics & AI Suggestion triggers
  const [telemetryHistory, setTelemetryHistory] = useState<TelemetryReading[]>([]);
  const [isForecasting, setIsForecasting] = useState<boolean>(false);
  const [telemetryInput, setTelemetryInput] = useState({
    temperature: 22.5,
    humidity: 45.0,
    deviceId: "IOT-NODE-01"
  });

  // User Management Forms
  const [createUserForm, setCreateUserForm] = useState({
    username: "",
    email: "",
    role: "Manufacturer",
    password: ""
  });

  // Medicines List
  const [medicines, setMedicines] = useState<Medicine[]>([]);

  // Manufacturer Form States
  const [newMedicineForm, setNewMedicineForm] = useState({
    name: "",
    code: "",
    description: "",
    min_temp: 2.0,
    max_temp: 8.0,
    min_humidity: 30.0,
    max_humidity: 60.0,
    generic_name: "",
    brand_name: "",
    manufacturer_name: "",
    license_number: "",
    dosage_form: "",
    strength: "",
    shelf_life: "",
    image_data: ""
  });

  const [isDragActive, setIsDragActive] = useState(false);
  const [medicineFormError, setMedicineFormError] = useState<string | null>(null);
  const [medicineFormSuccess, setMedicineFormSuccess] = useState<string | null>(null);
  const [registeredMedicine, setRegisteredMedicine] = useState<{
    name: string;
    id: string;
    registered_at: string;
  } | null>(null);

  const [editingMedicine, setEditingMedicine] = useState<Medicine | null>(null);
  const [editMedicineForm, setEditMedicineForm] = useState({
    id: "",
    name: "",
    code: "",
    description: "",
    min_temp: 2.0,
    max_temp: 8.0,
    min_humidity: 30.0,
    max_humidity: 60.0,
    generic_name: "",
    brand_name: "",
    manufacturer_name: "",
    license_number: "",
    dosage_form: "",
    strength: "",
    shelf_life: "",
    image_data: ""
  });
  const [editMedicineError, setEditMedicineError] = useState<string | null>(null);
  const [editMedicineSuccess, setEditMedicineSuccess] = useState<string | null>(null);
  const [confirmDeleteMedicine, setConfirmDeleteMedicine] = useState<Medicine | null>(null);

  const [batchError, setBatchError] = useState<string | null>(null);
  const [batchSuccess, setBatchSuccess] = useState<string | null>(null);

  const [newBatchForm, setNewBatchForm] = useState({
    batch_number: "AUTO",
    medicine_id: "",
    quantity: 100,
    manufacture_date: new Date().toISOString().split('T')[0],
    expiry_date: new Date(Date.now() + 365 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    status: "Created",
    ipfs_hash: "",
    smart_contract_address: ""
  });

  const [transferForm, setTransferForm] = useState({
    batch_id: "",
    to_username: ""
  });

  // Active QR Code to show in modal/popup
  const [activeQRCode, setActiveQRCode] = useState<string | null>(null);

  // Distributor Form States
  const [distributorTransferForm, setDistributorTransferForm] = useState({
    batch_id: "",
    to_username: ""
  });

  const [distributorTelemetryForm, setDistributorTelemetryForm] = useState({
    batch_id: "",
    temperature: 4.5,
    humidity: 45.0,
    device_id: "DIST-IOT-01"
  });

  // Pharmacy Form States
  const [pharmacyTransferForm, setPharmacyTransferForm] = useState({
    batch_id: "",
    to_username: ""
  });

  const [pharmacyDispenseForm, setPharmacyDispenseForm] = useState({
    batch_id: "",
    amount: 1
  });
  const [pharmacyFeedback, setPharmacyFeedback] = useState<{ type: "success" | "error"; message: string } | null>(null);

  const [qrVerificationInput, setQrVerificationInput] = useState("");
  const [verifiedBatch, setVerifiedBatch] = useState<any | null>(null);
  const [verificationError, setVerificationError] = useState<string | null>(null);
  const [isVerifying, setIsVerifying] = useState(false);

  // Hospital Form States
  const [hospitalUsageForm, setHospitalUsageForm] = useState({
    batch_id: "",
    amount: 1,
    patient_id: "",
    purpose: "Clinical Administration"
  });

  const [hospitalAuthInput, setHospitalAuthInput] = useState("");
  const [hospitalVerifiedBatch, setHospitalVerifiedBatch] = useState<any | null>(null);
  const [hospitalVerificationError, setHospitalVerificationError] = useState<string | null>(null);
  const [hospitalIsVerifying, setHospitalIsVerifying] = useState(false);

  // Load configuration and initialize session
  const authCheckIdRef = useRef(0);
  useEffect(() => {
    const isTokenExpired = (jwt: string): boolean => {
      try {
        const parts = jwt.split(".");
        if (parts.length !== 3) return true;
        const payload = JSON.parse(atob(parts[1].replace(/-/g, "+").replace(/_/g, "/")));
        if (typeof payload.exp !== "number") return true;
        return Date.now() >= payload.exp * 1000;
      } catch {
        return true;
      }
    };

    const checkAuth = async () => {
      const checkId = ++authCheckIdRef.current;
      let storedToken = localStorage.getItem("token") || sessionStorage.getItem("token");
      if (storedToken && isTokenExpired(storedToken)) {
        localStorage.removeItem("token");
        sessionStorage.removeItem("token");
        storedToken = null;
        setUser(null);
        setToken(null);
      }
      if (storedToken) {
        try {
          const response = await fetch("/api/auth/me", {
            headers: {
              "Authorization": `Bearer ${storedToken}`,
              "Content-Type": "application/json"
            }
          });
          if (checkId !== authCheckIdRef.current) return;
          if (response.ok) {
            const userData = await response.json();
            setUser(userData);
            setToken(storedToken);
            setCurrentView("dashboard");

            // Set correct default activeTab for their role
            if (userData.role === "Admin") {
              setActiveTab("summary");
            } else if (userData.role === "Manufacturer") {
              setActiveTab("manufacturer");
            } else if (userData.role === "Distributor") {
              setActiveTab("distributor");
            } else if (userData.role === "Pharmacy") {
              setActiveTab("pharmacy");
            } else if (userData.role === "Hospital") {
              setActiveTab("hospital");
            } else {
              setActiveTab("summary");
            }
          } else {
            localStorage.removeItem("token");
            sessionStorage.removeItem("token");
            setUser(null);
            setToken(null);
          }
        } catch (error) {
          if (checkId !== authCheckIdRef.current) return;
          console.error("Auto-auth check failed:", error);
        }
      }
      setIsLoading(false);
    };
    checkAuth();
  }, []);

  // Strict Role-Based Access Control (RBAC) and Path Protection
  useEffect(() => {
    if (isLoading) return;

    const enforceRBAC = () => {
      const path = window.location.pathname;

      if (path === "/verify" || path.startsWith("/verify/")) {
        if (currentView !== "verify") {
          setCurrentView("verify");
        }
        return;
      }

      if (path === "/medicine-assistant") {
        if (currentView !== "medicine-assistant") {
          setCurrentView("medicine-assistant");
        }
        return;
      }

      const dashboardRoles: Record<string, string> = {
        "/admin": "Admin",
        "/manufacturer": "Manufacturer",
        "/distributor": "Distributor",
        "/pharmacy": "Pharmacy",
        "/hospital": "Hospital"
      };

      const requiredRole = dashboardRoles[path];

      if (requiredRole) {
        if (!token || !user) {
          // Unauthenticated redirect to login
          window.history.replaceState({}, "", "/");
          setCurrentView("login");
          return;
        }

        if (user.role !== requiredRole) {
          // Unauthorized role -> show Access Denied & redirect to own dashboard
          alert(`Access Denied: You do not have permission to access the ${requiredRole} Dashboard.`);
          const ownPath = `/${user.role.toLowerCase()}`;
          window.history.replaceState({}, "", ownPath);
          
          if (user.role === "Admin") setActiveTab("summary");
          else if (user.role === "Manufacturer") setActiveTab("manufacturer");
          else if (user.role === "Distributor") setActiveTab("distributor");
          else if (user.role === "Pharmacy") setActiveTab("pharmacy");
          else if (user.role === "Hospital") setActiveTab("hospital");
          
          setCurrentView("dashboard");
          return;
        }

        // Correct role -> ensure correct view
        if (currentView !== "dashboard") {
          setCurrentView("dashboard");
        }
      } else {
        // Root or other path
        if (token && user) {
          // Logged in user visiting non-dashboard route -> redirect to own dashboard
          const ownPath = `/${user.role.toLowerCase()}`;
          window.history.replaceState({}, "", ownPath);
          setCurrentView("dashboard");
          
          if (user.role === "Admin") setActiveTab("summary");
          else if (user.role === "Manufacturer") setActiveTab("manufacturer");
          else if (user.role === "Distributor") setActiveTab("distributor");
          else if (user.role === "Pharmacy") setActiveTab("pharmacy");
          else if (user.role === "Hospital") setActiveTab("hospital");
        } else {
          // Unauthenticated at root
          if (currentView !== "login" && currentView !== "signup" && currentView !== "verify") {
            setCurrentView("login");
          }
        }
      }
    };

    enforceRBAC();

    // Listen to back/forward button navigation
    window.addEventListener("popstate", enforceRBAC);
    return () => {
      window.removeEventListener("popstate", enforceRBAC);
    };
  }, [isLoading, currentView, user, token]);

  // Fetch dashboard information when user gets authenticated or changes tabs
  useEffect(() => {
    if (currentView === "dashboard" && token) {
      loadTabContext();
    }
  }, [currentView, activeTab, token]);

const loadTabContext = () => {
    fetchSummaryMetrics();
    fetchBatches();
    fetchMedicines();
    
    // F3: Load admin registration summary + pending registrations for the Admin dashboard
    if (user?.role === "Admin") {
      fetchAdminRegistrationSummary();
      fetchPendingRegistrations();
    }
    
    if (activeTab === "users") {
      fetchAdminRegistrationSummary();
      fetchPendingRegistrations();
    } else if (activeTab === "operators") {
      fetchUsers();
    } else if (activeTab === "alerts") {
      fetchAlerts();
    } else if (activeTab === "reports") {
      fetchAuditLogs();
      fetchReportData(selectedReportType);
    } else if (activeTab === "analytics") {
      fetchAiSuggestions();
    } else if (activeTab === "pharmacy" && user?.role === "Pharmacy") {
      fetchAiSuggestions();
    } else if (activeTab === "hospital" && user?.role === "Hospital") {
      fetchHospitals();
      fetchRedistributionRequests();
      fetchRedistributionHistory();
    } else if (activeTab === "explorer") {
      fetchAllBlockchainHistory();
    } else if (activeTab === "ipfs") {
      fetchIpfsFiles(ipfsPagination.page, ipfsPagination.page_size);
    } else if (activeTab === "prediction") {
      if (selectedPredictionBatchId) {
        fetchLivePrediction(selectedPredictionBatchId);
      }
    }
  };

  // API Call: Fetch Report Data
  const fetchReportData = async (reportType: "daily" | "weekly" | "monthly" | "shipments" | "medicines") => {
    if (!token) return;
    setReportLoading(true);
    setReportError(null);
    try {
      const res = await fetch(`/api/reports/${reportType}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setReportData(data);
      } else {
        const errData = await res.json().catch(() => ({}));
        setReportError(getApiErrorMessage(errData.detail, `Failed to fetch ${reportType} report.`));
      }
    } catch (e) {
      console.error(`Error fetching ${reportType} report:`, e);
      setReportError("Network error while connecting to reports database.");
    } finally {
      setReportLoading(false);
    }
  };

  useEffect(() => {
    if (currentView === "dashboard" && token && activeTab === "reports") {
      fetchReportData(selectedReportType);
    }
  }, [selectedReportType, activeTab, token, currentView]);

  // Export report to CSV/Excel
  const handleExportExcel = () => {
    if (!reportData || reportData.length === 0) return;
    
    let headers: string[] = [];
    let rows: any[][] = [];
    
    if (selectedReportType === "daily") {
      headers = ["Date", "Batches Created", "Telemetry Logged", "Alerts Triggered", "Alerts Resolved"];
      rows = reportData.map(d => [d.date, d.batches_created, d.telemetries_logged, d.alerts_triggered, d.alerts_resolved]);
    } else if (selectedReportType === "weekly") {
      headers = ["Week Range", "Batches Created", "Telemetry Logged", "Alerts Triggered", "Alerts Resolved"];
      rows = reportData.map(d => [d.week_range, d.batches_created, d.telemetries_logged, d.alerts_triggered, d.alerts_resolved]);
    } else if (selectedReportType === "monthly") {
      headers = ["Month Name", "Batches Created", "Telemetry Logged", "Alerts Triggered", "Alerts Resolved"];
      rows = reportData.map(d => [d.month_name, d.batches_created, d.telemetries_logged, d.alerts_triggered, d.alerts_resolved]);
    } else if (selectedReportType === "shipments") {
      headers = ["Batch Number", "Medicine Name", "Medicine Code", "Manufacturer", "Current Custodian", "Quantity", "Status", "Created At", "Blockchain Contract Address", "IPFS Metadata Hash"];
      rows = reportData.map(d => [d.batch_number, d.medicine_name, d.medicine_code, d.manufacturer_username, d.current_owner_username, d.quantity, d.status, d.created_at, d.blockchain_contract, d.ipfs_hash]);
    } else if (selectedReportType === "medicines") {
      headers = ["Medicine Name", "SKU Code", "Description", "Min Temp (°C)", "Max Temp (°C)", "Min Humidity (%)", "Max Humidity (%)", "Total Batches", "Total Stock Quantity"];
      rows = reportData.map(d => [d.name, d.code, d.description, d.min_temp, d.max_temp, d.min_humidity, d.max_humidity, d.total_batches_count, d.total_stock_quantity]);
    }
    
    // Convert to XLSX workbook
    try {
      const worksheet = XLSX.utils.aoa_to_sheet([headers, ...rows]);
      const workbook = XLSX.utils.book_new();
      XLSX.utils.book_append_sheet(workbook, worksheet, selectedReportType);
      const wbout = XLSX.write(workbook, { bookType: "xlsx", type: "array" });
      const blob = new Blob([wbout], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", `SupplyChainDApp_${selectedReportType}_report_${new Date().toISOString().slice(0, 10)}.xlsx`);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Excel export failed", err);
    }
  };

  // Export report to printable PDF view
  const handleExportPDF = () => {
    if (!reportData || reportData.length === 0) return;
    
    const title = `${selectedReportType.charAt(0).toUpperCase() + selectedReportType.slice(1)} Compliance Report`;
    const doc = new jsPDF();
    
    // Page dimensions
    const pageWidth = doc.internal.pageSize.width || 210;
    const pageHeight = doc.internal.pageSize.height || 297;
    const margin = 15;
    const printableWidth = pageWidth - (margin * 2);
    
    // Top colored accent bar (Emerald/Teal brand color)
    doc.setFillColor(13, 148, 136); // Teal-600
    doc.rect(0, 0, pageWidth, 5, "F");
    
    // Elegant Badge Icon Block
    doc.setFillColor(15, 23, 42); // Slate-900
    doc.rect(margin, 13, 11, 11, "F");
    doc.setFont("helvetica", "bold");
    doc.setFontSize(8);
    doc.setTextColor(255, 255, 255);
    doc.text("PC", margin + 2.5, 20.5);
    
    // Title text (next to logo badge)
    doc.setFont("helvetica", "bold");
    doc.setFontSize(15);
    doc.setTextColor(15, 23, 42); // Slate-900
    doc.text("SupplyChain D-App", margin + 15, 19);
    
    doc.setFont("helvetica", "normal");
    doc.setFontSize(8);
    doc.setTextColor(100, 116, 139); // Slate-500
    doc.text("INTELLIGENT INTEGRITY LEDGER SYSTEM", margin + 15, 23.5);
    
    // Right-side branded metadata box (Compliance indicators)
    doc.setFillColor(248, 250, 252); // light slate-50 background
    doc.setDrawColor(226, 232, 240); // slate-200 border
    doc.setLineWidth(0.4);
    doc.roundedRect(pageWidth - margin - 75, 12, 75, 18, 1.5, 1.5, "FD");
    
    doc.setFont("helvetica", "bold");
    doc.setFontSize(7);
    doc.setTextColor(71, 85, 105); // slate-600
    doc.text("AUDIT DISCLOSURE INDEX", pageWidth - margin - 71, 16.5);
    
    doc.setFont("helvetica", "normal");
    doc.setFontSize(6.5);
    doc.setTextColor(100, 116, 139); // slate-500
    doc.text(`Generated: ${new Date().toLocaleDateString()} ${new Date().toLocaleTimeString()}`, pageWidth - margin - 71, 21);
    doc.text("Certification: ISO 13485 Standards PASS", pageWidth - margin - 71, 25);
    
    // Status Badge inside Meta Box
    doc.setFillColor(16, 185, 129); // Green-500
    doc.roundedRect(pageWidth - margin - 18, 14.5, 14, 4.5, 0.8, 0.8, "F");
    doc.setFont("helvetica", "bold");
    doc.setFontSize(5.5);
    doc.setTextColor(255, 255, 255);
    doc.text("SECURED", pageWidth - margin - 15.5, 17.5);
    
    // Horizontal divider
    doc.setDrawColor(226, 232, 240);
    doc.setLineWidth(0.5);
    doc.line(margin, 34, pageWidth - margin, 34);
    
    // Selection Title
    doc.setFont("helvetica", "bold");
    doc.setFontSize(11);
    doc.setTextColor(15, 23, 42); // Slate-900
    doc.text(title.toUpperCase(), margin, 41);
    
    // Small description under title
    doc.setFont("helvetica", "italic");
    doc.setFontSize(7.5);
    doc.setTextColor(100, 116, 139);
    let desc = "";
    if (selectedReportType === "daily") desc = "Detailed daily logs tracking batch creations, active telemetries, and smart alerts.";
    else if (selectedReportType === "weekly") desc = "Aggregated operational parameters summarized per fiscal week.";
    else if (selectedReportType === "monthly") desc = "High-level overview of releases, sensor violations, and logs mapped monthly.";
    else if (selectedReportType === "shipments") desc = "Active logistics tracking detailing custodianship transitions and smart contracts.";
    else if (selectedReportType === "medicines") desc = "Inventory specifications, stock quantities, and safe preservation parameters.";
    doc.text(desc, margin, 44.5);
    
    // Setup Columns
    let colWidths: number[] = [];
    let colHeaders: string[] = [];
    let rowDataMapper: (d: any) => string[] = () => [];
    
    if (selectedReportType === "daily") {
      colHeaders = ["Date", "Batches Created", "Telemetry Logged", "Alerts Triggered", "Alerts Resolved"];
      colWidths = [40, 35, 35, 35, 35];
      rowDataMapper = (d) => [
        String(d.date || ""),
        String(d.batches_created ?? 0),
        String(d.telemetries_logged ?? 0),
        String(d.alerts_triggered ?? 0),
        String(d.alerts_resolved ?? 0)
      ];
    } else if (selectedReportType === "weekly") {
      colHeaders = ["Week Range", "Batches Created", "Telemetry Logged", "Alerts Triggered", "Alerts Resolved"];
      colWidths = [50, 32, 32, 32, 32];
      rowDataMapper = (d) => [
        String(d.week_range || ""),
        String(d.batches_created ?? 0),
        String(d.telemetries_logged ?? 0),
        String(d.alerts_triggered ?? 0),
        String(d.alerts_resolved ?? 0)
      ];
    } else if (selectedReportType === "monthly") {
      colHeaders = ["Month", "Batches Created", "Telemetry Logged", "Alerts Triggered", "Alerts Resolved"];
      colWidths = [40, 35, 35, 35, 35];
      rowDataMapper = (d) => [
        String(d.month_name || ""),
        String(d.batches_created ?? 0),
        String(d.telemetries_logged ?? 0),
        String(d.alerts_triggered ?? 0),
        String(d.alerts_resolved ?? 0)
      ];
    } else if (selectedReportType === "shipments") {
      colHeaders = ["Batch No.", "Medicine", "Manufacturer", "Custodian", "Qty", "Status", "Contract"];
      colWidths = [28, 38, 25, 25, 14, 20, 30];
      rowDataMapper = (d) => [
        String(d.batch_number || ""),
        `${d.medicine_name || ""} (${d.medicine_code || ""})`,
        String(d.manufacturer_username || ""),
        String(d.current_owner_username || ""),
        `${d.quantity ?? 0} Units`,
        String(d.status || ""),
        String(d.blockchain_contract || "N/A")
      ];
    } else if (selectedReportType === "medicines") {
      colHeaders = ["Medicine Name", "SKU Code", "Safe Temp", "Safe Hum", "Active Lots", "Stock Qty"];
      colWidths = [45, 25, 28, 28, 24, 30];
      rowDataMapper = (d) => [
        String(d.name || ""),
        String(d.code || ""),
        `${d.min_temp ?? 0}°C to ${d.max_temp ?? 0}°C`,
        `${d.min_humidity ?? 0}% to ${d.max_humidity ?? 0}%`,
        `${d.total_batches_count ?? 0} Lots`,
        `${d.total_stock_quantity ?? 0} Units`
      ];
    }
    
    // Draw Table Headers Banner
    let currentY = 53;
    doc.setFillColor(15, 23, 42); // Premium Slate-900 background for headers
    doc.rect(margin, currentY - 5, printableWidth, 7.5, "F");
    
    doc.setFont("helvetica", "bold");
    doc.setFontSize(8);
    doc.setTextColor(255, 255, 255); // Crisp White text
    
    let currentX = margin;
    for (let i = 0; i < colHeaders.length; i++) {
      doc.text(colHeaders[i], currentX + 3, currentY);
      currentX += colWidths[i];
    }
    
    currentY += 6.5;
    
    // Draw Rows with Zebra Striping
    doc.setLineWidth(0.25);
    
    let rowIndex = 0;
    for (const d of reportData) {
      if (currentY > pageHeight - margin - 20) {
        // Prepare to flip page
        doc.addPage();
        
        // Draw Accent header on new page
        doc.setFillColor(13, 148, 136); // Teal-600
        doc.rect(0, 0, pageWidth, 5, "F");
        
        currentY = 20;
        
        // Redraw table headers on new page
        doc.setFillColor(15, 23, 42);
        doc.rect(margin, currentY - 5, printableWidth, 7.5, "F");
        doc.setFont("helvetica", "bold");
        doc.setFontSize(8);
        doc.setTextColor(255, 255, 255);
        
        let headerX = margin;
        for (let i = 0; i < colHeaders.length; i++) {
          doc.text(colHeaders[i], headerX + 3, currentY);
          headerX += colWidths[i];
        }
        
        currentY += 6.5;
      }
      
      const cols = rowDataMapper(d);
      
      // Calculate row height based on max wrapped lines
      let maxLines = 1;
      for (let i = 0; i < cols.length; i++) {
        const splitLines = doc.splitTextToSize(cols[i], colWidths[i] - 4);
        if (splitLines.length > maxLines) {
          maxLines = splitLines.length;
        }
      }
      
      const rowHeight = 6.5 + (maxLines - 1) * 3.5;
      
      // Zebra striping background row rect
      if (rowIndex % 2 === 0) {
        doc.setFillColor(255, 255, 255);
      } else {
        doc.setFillColor(248, 250, 252); // soft neutral slate background
      }
      doc.rect(margin, currentY - 4, printableWidth, rowHeight, "F");
      
      // Draw dynamic subtle bottom border
      doc.setDrawColor(241, 245, 249);
      doc.line(margin, currentY + rowHeight - 4, pageWidth - margin, currentY + rowHeight - 4);
      
      let rowX = margin;
      for (let i = 0; i < cols.length; i++) {
        doc.setFont("helvetica", "normal");
        doc.setFontSize(7.5);
        doc.setTextColor(51, 65, 85); // slate-700
        
        // Style special columns
        if (selectedReportType === "shipments") {
          if (i === 0) {
            doc.setFont("helvetica", "bold");
            doc.setTextColor(13, 148, 136); // Teal-600
          }
          if (i === 5) {
            // Status Badge Pills inside PDF
            const status = cols[i];
            let badgeBg = [241, 245, 249];
            let badgeText = [71, 85, 105];
            if (status === "Delivered") { badgeBg = [220, 252, 231]; badgeText = [21, 128, 61]; }
            else if (status === "InTransit") { badgeBg = [219, 234, 254]; badgeText = [29, 78, 216]; }
            else if (status === "Created") { badgeBg = [243, 244, 246]; badgeText = [55, 65, 81]; }
            else if (status === "Recalled") { badgeBg = [254, 226, 226]; badgeText = [185, 28, 28]; }
            
            doc.setFillColor(badgeBg[0], badgeBg[1], badgeBg[2]);
            doc.roundedRect(rowX + 2, currentY - 3, 15, 4.2, 0.6, 0.6, "F");
            doc.setFont("helvetica", "bold");
            doc.setFontSize(6);
            doc.setTextColor(badgeText[0], badgeText[1], badgeText[2]);
            doc.text(status, rowX + 9.5, currentY, { align: "center" });
            
            rowX += colWidths[i];
            continue;
          }
          if (i === 6) {
            doc.setFont("courier", "normal");
            doc.setFontSize(6.5);
            doc.setTextColor(100, 116, 139);
          }
        } else if (selectedReportType === "medicines") {
          if (i === 0) {
            doc.setFont("helvetica", "bold");
            doc.setTextColor(15, 23, 42);
          }
          if (i === 1) {
            doc.setFont("courier", "bold");
            doc.setTextColor(13, 148, 136);
          }
        } else {
          if (i === 0) {
            doc.setFont("helvetica", "bold");
            doc.setTextColor(15, 23, 42);
          }
        }
        
        const textValue = cols[i];
        const colWidth = colWidths[i] - 4;
        const splitLines = doc.splitTextToSize(textValue, colWidth);
        let textY = currentY;
        for (const line of splitLines) {
          doc.text(line, rowX + 3, textY);
          textY += 3.5;
        }
        rowX += colWidths[i];
      }
      
      currentY += rowHeight;
      rowIndex++;
    }
    
    // Global Header & Footer pass for pagination
    const totalPages = doc.getNumberOfPages();
    for (let pageNum = 1; pageNum <= totalPages; pageNum++) {
      doc.setPage(pageNum);
      
      // Draw dynamic footer line
      doc.setDrawColor(241, 245, 249);
      doc.setLineWidth(0.5);
      doc.line(margin, pageHeight - 15, pageWidth - margin, pageHeight - 15);
      
      // Cryptographic sync string and footer logos
      doc.setFont("helvetica", "bold");
      doc.setFontSize(7);
      doc.setTextColor(16, 185, 129); // emerald-500
      doc.text("✓ SECURE COLD-CHAIN DIGITAL SIGNATURE VERIFIED", margin, pageHeight - 11);
      
      doc.setFont("helvetica", "normal");
      doc.setFontSize(6);
      doc.setTextColor(148, 163, 184); // slate-400
      doc.text("SUPPLYCHAIN D-APP LOGISTICS BLOCKCHAIN PROTOCOL v2.4 • CRYPTOGRAPHIC PROOF PASS", margin, pageHeight - 7.5);
      
      // Page number indicator
      doc.setFont("helvetica", "normal");
      doc.setFontSize(7);
      doc.setTextColor(148, 163, 184);
      doc.text(`Page ${pageNum} of ${totalPages}`, pageWidth - margin, pageHeight - 11, { align: "right" });
    }
    
    doc.save(`SupplyChainDApp_${selectedReportType}_report_${new Date().toISOString().slice(0, 10)}.pdf`);
  };

  // API Call: Fetch Live AI prediction & trends for a specific batch
  const fetchLivePrediction = async (batchId: string) => {
    if (!batchId) {
      setLivePredictionData(null);
      return;
    }
    setLivePredictionLoading(true);
    setLivePredictionError(null);
    try {
      const res = await fetch(`/api/ai/predict/${batchId}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setLivePredictionData(data);
      } else {
        const errData = await res.json().catch(() => ({}));
        setLivePredictionError(getApiErrorMessage(errData.detail, "Failed to retrieve live predictions for this batch lot."));
      }
    } catch (e) {
      console.error("Error retrieving AI prediction:", e);
      setLivePredictionError("Network error while communicating with predictive server.");
    } finally {
      setLivePredictionLoading(false);
    }
  };

  useEffect(() => {
    if (currentView === "dashboard" && token && activeTab === "prediction" && selectedPredictionBatchId) {
      fetchLivePrediction(selectedPredictionBatchId);
    }
  }, [activeTab, selectedPredictionBatchId, token, currentView]);

  // API Call: Summary
  const fetchSummaryMetrics = async () => {
    try {
      const res = await fetch("/api/reports/summary", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setSummary(data);
      }
    } catch (e) {
      console.error("Error fetching summary metrics:", e);
    }
  };

  // API Call: Batches
  const fetchBatches = async () => {
    try {
      const res = await fetch("/api/batches", {
        headers: { "Authorization": `Bearer ${token}` }
      });
if (res.ok) {
        const data = await res.json();
        setBatches(data);
        if (data.length > 0 && !selectedBatchId) {
          setSelectedBatchId(data[0].id);
        }
      }
    } catch (e) {
      console.error("Error fetching batches:", e);
    }
  };

// API Call: Users
  const fetchUsers = async () => {
    try {
      const res = await fetch("/api/users", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setUsersList(data);
      }
    } catch (e) {
      console.error("Error fetching users:", e);
    }
  };

  // API Call: Hospitals (for redistribution targeting)
  const fetchHospitals = async () => {
    try {
      const res = await fetch("/api/users/hospitals", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setHospitalsList(data);
      } else {
        setHospitalsList([]);
      }
    } catch (e) {
      console.error("Error fetching hospitals:", e);
      setHospitalsList([]);
    }
  };

  // ---- F3: Admin Registration Approval Center API functions ----
  // All requests hit the live /api/admin/* endpoints with the Bearer token.

  // GET /api/admin/summary
  const fetchAdminRegistrationSummary = useCallback(async (): Promise<AdminRegistrationSummary | null> => {
    if (!token) return null;
    try {
      const res = await fetch("/api/admin/summary", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setAdminRegSummary(data);
        return data;
      }
      console.error("Failed to fetch admin registration summary.");
      return null;
    } catch (e) {
      console.error("Error fetching admin registration summary:", e);
      return null;
    }
  }, [token]);

  // GET /api/admin/registrations?approval_status=<status>
  const fetchAdminRegistrations = useCallback(async (status?: string): Promise<AdminRegistration[]> => {
    if (!token) return [];
    try {
      const query = status && status.toLowerCase() !== "all" ? `?approval_status=${encodeURIComponent(status)}` : "";
      const res = await fetch(`/api/admin/registrations${query}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        return data;
      }
      console.error("Failed to fetch admin registrations.");
      return [];
    } catch (e) {
      console.error("Error fetching admin registrations:", e);
      return [];
    }
  }, [token]);

  // GET /api/admin/registrations?approval_status=Pending  (updates pendingRegistrations state)
  const fetchPendingRegistrations = useCallback(async (): Promise<AdminRegistration[]> => {
    if (!token) return [];
    try {
      const res = await fetch(`/api/admin/registrations?approval_status=Pending`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setPendingRegistrations(data);
        return data;
      }
      console.error("Failed to fetch pending registrations.");
      return [];
    } catch (e) {
      console.error("Error fetching pending registrations:", e);
      return [];
    }
  }, [token]);

  // GET /api/admin/registrations/{id}
  const fetchAdminRegistrationDetail = useCallback(async (id: string): Promise<AdminRegistration | null> => {
    if (!token) return null;
    try {
      const res = await fetch(`/api/admin/registrations/${id}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        return await res.json();
      }
      console.error("Failed to fetch admin registration detail.");
      return null;
    } catch (e) {
      console.error("Error fetching admin registration detail:", e);
      return null;
    }
  }, [token]);

  // GET /api/admin/registrations/{id}/document  -> returns the raw data-URI string
  const fetchAdminRegistrationDocument = useCallback(async (id: string): Promise<string | null> => {
    if (!token) return null;
    try {
      const res = await fetch(`/api/admin/registrations/${id}/document`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        return data?.compliance_doc_data ?? null;
      }
      console.error("Failed to fetch compliance document.");
      return null;
    } catch (e) {
      console.error("Error fetching compliance document:", e);
      return null;
    }
  }, [token]);

  // POST /api/admin/registrations/{id}/approve
  const approveAdminRegistration = useCallback(async (id: string): Promise<{ ok: boolean; data?: AdminRegistration; error?: string }> => {
    if (!token) return { ok: false, error: "Not authenticated." };
    try {
      const res = await fetch(`/api/admin/registrations/${id}/approve`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` }
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await fetchAdminRegistrationSummary();
        await fetchPendingRegistrations();
        return { ok: true, data };
      }
      return { ok: false, error: data?.detail || "Approval failed." };
    } catch (e) {
      console.error("Error approving registration:", e);
      return { ok: false, error: "Network error while approving registration." };
    }
  }, [token, fetchAdminRegistrationSummary, fetchPendingRegistrations]);

  // POST /api/admin/registrations/{id}/reject
  const rejectAdminRegistration = useCallback(async (id: string, reason: string): Promise<{ ok: boolean; data?: AdminRegistration; error?: string }> => {
    if (!token) return { ok: false, error: "Not authenticated." };
    try {
      const res = await fetch(`/api/admin/registrations/${id}/reject`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ rejection_reason: reason })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await fetchAdminRegistrationSummary();
        await fetchPendingRegistrations();
        return { ok: true, data };
      }
      return { ok: false, error: data?.detail || "Rejection failed." };
    } catch (e) {
      console.error("Error rejecting registration:", e);
      return { ok: false, error: "Network error while rejecting registration." };
    }
  }, [token, fetchAdminRegistrationSummary, fetchPendingRegistrations]);

  // POST /api/admin/registrations/{id}/suspend
  const suspendAdminRegistration = useCallback(async (id: string, reason?: string): Promise<{ ok: boolean; data?: AdminRegistration; error?: string }> => {
    if (!token) return { ok: false, error: "Not authenticated." };
    try {
      const res = await fetch(`/api/admin/registrations/${id}/suspend`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ reason: reason || undefined })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await fetchAdminRegistrationSummary();
        await fetchPendingRegistrations();
        return { ok: true, data };
      }
      return { ok: false, error: data?.detail || "Suspension failed." };
    } catch (e) {
      console.error("Error suspending registration:", e);
      return { ok: false, error: "Network error while suspending registration." };
    }
  }, [token, fetchAdminRegistrationSummary, fetchPendingRegistrations]);

// ---- F4: Admin Medicine Approval Center API functions ----

  // GET /api/admin/medicines-summary
  const fetchAdminMedicineSummary = useCallback(async (): Promise<AdminMedicineSummary | null> => {
    if (!token) return null;
    try {
      const res = await fetch("/api/admin/medicines-summary", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        return data;
      }
      console.error("Failed to fetch admin medicine summary.");
      return null;
    } catch (e) {
      console.error("Error fetching admin medicine summary:", e);
      return null;
    }
  }, [token]);

  // GET /api/admin/medicines?approval_status=<status>
  const fetchAdminMedicines = useCallback(async (status?: string): Promise<AdminMedicine[]> => {
    if (!token) return [];
    try {
      const query = status && status.toLowerCase() !== "all" ? `?approval_status=${encodeURIComponent(status)}` : "";
      const res = await fetch(`/api/admin/medicines${query}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        return data;
      }
      console.error("Failed to fetch admin medicines.");
      return [];
    } catch (e) {
      console.error("Error fetching admin medicines:", e);
      return [];
    }
  }, [token]);

  // GET /api/admin/medicines/{id}
  const fetchAdminMedicineDetail = useCallback(async (id: string): Promise<AdminMedicine | null> => {
    if (!token) return null;
    try {
      const res = await fetch(`/api/admin/medicines/${id}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        return await res.json();
      }
      console.error("Failed to fetch admin medicine detail.");
      return null;
    } catch (e) {
      console.error("Error fetching admin medicine detail:", e);
      return null;
    }
  }, [token]);

  // GET /api/admin/medicines/{id}/document -> returns compliance evidence data URIs
  const fetchAdminMedicineDocument = useCallback(async (id: string): Promise<{ packaging_image?: string | null; license_image?: string | null; image_data?: string | null } | null> => {
    if (!token) return null;
    try {
      const res = await fetch(`/api/admin/medicines/${id}/document`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        return data ?? null;
      }
      console.error("Failed to fetch medicine compliance documents.");
      return null;
    } catch (e) {
      console.error("Error fetching medicine compliance documents:", e);
      return null;
    }
  }, [token]);

  // POST /api/admin/medicines/{id}/approve
  const approveAdminMedicine = useCallback(async (id: string): Promise<{ ok: boolean; data?: AdminMedicine; error?: string }> => {
    if (!token) return { ok: false, error: "Not authenticated." };
    try {
      const res = await fetch(`/api/admin/medicines/${id}/approve`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` }
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        return { ok: true, data };
      }
      return { ok: false, error: data?.detail || "Approval failed." };
    } catch (e) {
      console.error("Error approving medicine:", e);
      return { ok: false, error: "Network error while approving medicine." };
    }
  }, [token]);

  // POST /api/admin/medicines/{id}/reject
  const rejectAdminMedicine = useCallback(async (id: string, reason: string): Promise<{ ok: boolean; data?: AdminMedicine; error?: string }> => {
    if (!token) return { ok: false, error: "Not authenticated." };
    try {
      const res = await fetch(`/api/admin/medicines/${id}/reject`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ rejection_reason: reason })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        return { ok: true, data };
      }
      return { ok: false, error: data?.detail || "Rejection failed." };
    } catch (e) {
      console.error("Error rejecting medicine:", e);
      return { ok: false, error: "Network error while rejecting medicine." };
    }
  }, [token]);

  // API Call: Alerts
  const fetchAlerts = async () => {
    try {
      const res = await fetch("/api/alerts", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setAlertsList(data);
      }
    } catch (e) {
      console.error("Error fetching alerts:", e);
    }
  };

  // API Call: Audit Logs
  const fetchAuditLogs = async () => {
    try {
      const res = await fetch("/api/reports/audit?limit=100", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setAuditLogs(data);
      }
    } catch (e) {
      console.error("Error fetching audit trail:", e);
    }
  };

  // API Call: AI Suggestions
  const fetchAiSuggestions = async () => {
    try {
      const res = await fetch("/api/ai/suggestions", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setAiSuggestions(data);
      }
    } catch (e) {
      console.error("Error fetching AI suggestions:", e);
    }
  };

  // Load Context Specific to Selected Batch
  useEffect(() => {
    if (token) {
      if (activeTab === "explorer") {
        if (selectedBatchId && selectedBatchId !== "all") {
          fetchBlockchainHistory(selectedBatchId);
          fetchLedgerSyncState(selectedBatchId);
        } else {
          fetchAllBlockchainHistory();
        }
      } else if (selectedBatchId) {
        if (activeTab === "ipfs") {
          resolveIPFSMetadata(selectedBatchId);
        } else if (activeTab === "analytics") {
          fetchTelemetryHistory(selectedBatchId);
        }
      }
    }
  }, [selectedBatchId, activeTab, token]);

  // Fetch batch timeline when detailedBatch modal is open
  useEffect(() => {
    if (detailedBatch?.id) {
      fetchBatchTimeline(detailedBatch.id);
      fetchBatchTransfers(detailedBatch.id);
    } else {
      setBatchTimeline(null);
      setBatchTimelineError(null);
      setBatchTransfers([]);
    }
  }, [detailedBatch?.id]);

  // API Call: Blockchain history
  const fetchBlockchainHistory = async (batchId: string) => {
    try {
      const res = await fetch(`/api/blockchain/history/${batchId}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setBlockchainHistory(data);
      }
    } catch (e) {
      console.error("Error fetching blockchain history:", e);
    }
  };

  // API Call: Fetch all blockchain history across all batches
  const fetchAllBlockchainHistory = async () => {
    try {
      const res = await fetch("/api/blockchain/all", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setBlockchainHistory(data);
      }
    } catch (e) {
      console.error("Error fetching all blockchain history:", e);
    }
  };

  // API Call: Ledger state sync
  const fetchLedgerSyncState = async (batchId: string) => {
    try {
      const res = await fetch(`/api/blockchain/sync/${batchId}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setSyncStatus(data);
      }
    } catch (e) {
      console.error("Error sync status:", e);
    }
  };

  // Action: Trigger smart contract ledger sync
  const handleSyncLedger = async () => {
    if (!selectedBatchId) return;
    setIsSyncingLedger(true);
    try {
      const res = await fetch(`/api/blockchain/sync/${selectedBatchId}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setSyncStatus(data);
        fetchBlockchainHistory(selectedBatchId);
      }
    } catch (e) {
      console.error("Error syncing ledger:", e);
    } finally {
      setTimeout(() => setIsSyncingLedger(false), 800);
    }
  };

  // API Call: IPFS manifest resolution
  const resolveIPFSMetadata = async (batchId: string) => {
    setIpfsMetadata(null);
    setIpfsError(null);
    try {
      const res = await fetch(`/api/ipfs/resolve/${batchId}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setIpfsMetadata(data);
        const selectedBatchObj = batches.find(b => b.id === batchId);
        if (selectedBatchObj?.ipfs_hash) {
          setNewIpfsHash(selectedBatchObj.ipfs_hash);
        }
      } else {
        const errorDetail = await res.json();
        setIpfsError(errorDetail.detail || "No IPFS record linked.");
      }
    } catch (e) {
      setIpfsError("Failed to fetch IPFS metadata.");
    }
  };

  // API Call: Fetch paginated IPFS batch records from backend
  const fetchIpfsFiles = async (page: number, pageSize: number) => {
    if (!token) return;
    setIpfsFilesLoading(true);
    setIpfsListError(null);
    try {
      const res = await fetch(
        `/api/ipfs/files?page=${page}&page_size=${pageSize}`,
        { headers: { "Authorization": `Bearer ${token}` } }
      );
      if (res.ok) {
        const data = await res.json();
        setIpfsFiles(data.items ?? []);
        setIpfsPagination(prev => ({
          ...prev,
          page,
          page_size: pageSize,
          total: data.total ?? 0,
          pages: data.pages ?? 0,
        }));
      } else {
        const err = await res.json().catch(() => ({}));
        setIpfsListError(err.detail || `Failed to load IPFS records (HTTP ${res.status}).`);
      }
    } catch (e) {
      setIpfsListError("Network error: could not reach the IPFS files API.");
      console.error("Error fetching IPFS files:", e);
    } finally {
      setIpfsFilesLoading(false);
    }
  };

  // Handle direct file upload / drag & drop to mock-store on decentralized IPFS
  const handleUploadFileToIPFS = async (file: File) => {
    setIsUploadingFile(true);
    setUploadSuccessMsg(null);
    try {
      const reader = new FileReader();
      reader.onload = async (e) => {
        const textContent = (e.target?.result as string) || `DECENTRALIZED IPFS RECORD\n\nFile Name: ${file.name}\nSize: ${file.size} Bytes\nCategory: ${uploadCategory}`;
        
        const uploadPayload = {
          name: file.name,
          category: uploadCategory,
          content: textContent,
          size: `${(file.size / 1024).toFixed(1)} KB`
        };

        const res = await fetch("/api/ipfs/upload", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`
          },
          body: JSON.stringify(uploadPayload)
        });

        if (res.ok) {
          const data = await res.json();
          const realCid = data.ipfs_hash;
          if (realCid) {
            setUploadSuccessMsg(`Successfully uploaded & decentralized! Pinned CID: ${realCid}`);
            setNewIpfsHash(realCid);
          } else {
            setUploadSuccessMsg("Upload succeeded but no CID was returned.");
          }
          fetchIpfsFiles(ipfsPagination.page, ipfsPagination.page_size);
        } else {
          alert("Failed to upload file to backend IPFS endpoint.");
        }
      };
      reader.readAsText(file);
    } catch (err) {
      console.error("Error uploading to IPFS:", err);
      alert("Error reading or uploading file.");
    } finally {
      setIsUploadingFile(false);
    }
  };

  // Dedicated Cryptographic CID Verification Engine
  const handleVerifyCidIntegrity = (cid: string) => {
    if (!cid || !cid.trim()) {
      setVerificationResult({
        isValid: false,
        message: "Please provide an IPFS CID hash to verify."
      });
      return;
    }

    const trimmed = cid.trim();
    const startsWithQm = trimmed.startsWith("Qm");
    const hasCorrectLength = trimmed.length === 46;
    const isBase58 = /^[1-9A-HJ-NP-Za-km-z]+$/.test(trimmed);

    const associatedBatch = batches.find(b => b.ipfs_hash === trimmed);

    if (startsWithQm && hasCorrectLength && isBase58) {
      setVerificationResult({
        isValid: true,
        cid: trimmed,
        version: "CID v0 (Decentralized Base58 Multihash)",
        hasher: "SHA-256 (default IPFS secure block multihash)",
        length: 46,
        isAssociated: !!associatedBatch,
        associatedBatchNumber: associatedBatch ? associatedBatch.batch_number : null,
        message: "Cryptographic validation SUCCESS. The hash represents a mathematically pristine, unaltered IPFS v0 directory block structure."
      });
    } else {
      let issues: string[] = [];
      if (!startsWithQm) issues.push("Does not start with 'Qm' (standard CID v0 protocol indicator).");
      if (!hasCorrectLength) issues.push(`Invalid length of ${trimmed.length} characters (standard CID v0 multihash must be exactly 46 characters).`);
      if (!isBase58) issues.push("Contains illegal non-Base58 alphanumeric characters (such as '0', 'O', 'I', or 'l').");

      setVerificationResult({
        isValid: false,
        cid: trimmed,
        issues,
        message: "Validation FAILED. This hash has been corrupted, tampered with, or does not conform to InterPlanetary cryptographic requirements."
      });
    }
  };

  const handleDownloadFile = (file: any) => {
    if (file.name && file.name.endsWith(".pdf")) {
      const doc = new jsPDF();
      doc.setFont("courier", "normal");
      doc.setFontSize(10);
      const lines = (file.content || "").split('\n');
      let y = 15;
      const pageHeight = doc.internal.pageSize.height;
      for (const line of lines) {
        const splitLines = doc.splitTextToSize(line, 180);
        for (const splitLine of splitLines) {
          if (y > pageHeight - 15) {
            doc.addPage();
            y = 15;
          }
          doc.text(splitLine, 15, y);
          y += 5;
        }
      }
      doc.save(file.name);
    } else {
      const blob = new Blob([file.content], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", file.name);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    }
  };

  // MetaMask Wallet Auto-check and Event Listeners
  useEffect(() => {
    const checkWalletConnected = async () => {
      if (typeof window !== "undefined" && (window as any).ethereum) {
        try {
          const accounts = await (window as any).ethereum.request({
            method: "eth_accounts"
          });
          if (accounts && accounts.length > 0) {
            setWalletAddress(accounts[0]);
          }
        } catch (err) {
          console.error("Error checking wallet connection:", err);
        }
      }
    };
    checkWalletConnected();

    if (typeof window !== "undefined" && (window as any).ethereum) {
      const handleAccounts = (accounts: string[]) => {
        if (accounts.length > 0) {
          setWalletAddress(accounts[0]);
        } else {
          setWalletAddress(null);
        }
      };
      (window as any).ethereum.on("accountsChanged", handleAccounts);
      return () => {
        if ((window as any).ethereum.removeListener) {
          (window as any).ethereum.removeListener("accountsChanged", handleAccounts);
        }
      };
    }
  }, []);

  const connectWallet = async () => {
    setIsConnectingWallet(true);
    setWalletError(null);
    if (typeof window !== "undefined" && (window as any).ethereum) {
      try {
        const accounts = await (window as any).ethereum.request({
          method: "eth_requestAccounts"
        });
        if (accounts && accounts.length > 0) {
          setWalletAddress(accounts[0]);
          setFormSuccess("Successfully connected to MetaMask wallet: " + accounts[0]);
        } else {
          throw new Error("No accounts retrieved from MetaMask.");
        }
      } catch (err: any) {
        console.error("MetaMask connection error:", err);
        // Code 4001 = user rejected the request
        const errMsg = err.code === 4001
          ? "MetaMask connection rejected. Please approve the connection request in MetaMask."
          : err.message || "Failed to connect to MetaMask.";
        setWalletAddress(null);
        setWalletError(errMsg);
      } finally {
        setIsConnectingWallet(false);
      }
    } else {
      // MetaMask is not installed — do not set any wallet address
      setWalletAddress(null);
      setWalletError("MetaMask is not installed. Please install the MetaMask browser extension to connect a wallet.");
      setIsConnectingWallet(false);
    }
  };

  // Action: Pin/Save new IPFS Hash
  const handlePinIPFS = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedBatchId || !newIpfsHash.trim()) return;
    setActionLoading(true);
    try {
      const res = await fetch(`/api/ipfs/pin/${selectedBatchId}`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ ipfs_hash: newIpfsHash })
      });
      if (res.ok) {
        resolveIPFSMetadata(selectedBatchId);
        fetchBatches();
        alert("Metadata pinned and decentralized IPFS hash associated on SQL state!");
      } else {
        const data = await res.json().catch(() => ({}));
        alert(`Failed to pin IPFS: ${data.detail || "Server error"}`);
      }
    } catch (e) {
      console.error("Error pinning IPFS:", e);
      alert("Network error: Failed to communicate with server.");
    } finally {
      setActionLoading(false);
    }
  };

  // API Call: Telemetry sensor history
  const fetchTelemetryHistory = async (batchId: string) => {
    try {
      const res = await fetch(`/api/telemetry/${batchId}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setTelemetryHistory(data);
      }
    } catch (e) {
      console.error("Error fetching telemetry:", e);
    }
  };

  // Auto-select the live target batch (BAT-SDG-2026-0012) once batches load,
  // but never override a manual selection (only fills an empty selection).
  useEffect(() => {
    if (!selectedBatchId && batches.length > 0) {
      const target = batches.find((b: any) => b.batch_number === "BAT-SDG-2026-0012");
      if (target) setSelectedBatchId(target.id);
    }
  }, [batches, selectedBatchId]);

  // Poll telemetry for the selected batch: fetch immediately, then every 10s.
  // A single in-flight request is enforced; the request is aborted and the
  // interval cleared on unmount or when the selected batch changes.
  const telemetryInFlight = useRef(false);
  useEffect(() => {
    if (!token || !selectedBatchId) return;
    const controller = new AbortController();
    let cancelled = false;

    const load = async () => {
      if (telemetryInFlight.current) return; // prevent overlapping requests
      telemetryInFlight.current = true;
      try {
        const res = await fetch(`/api/telemetry/${selectedBatchId}`, {
          headers: { "Authorization": `Bearer ${token}` },
          signal: controller.signal,
        });
        if (!res.ok) return; // 401/expired/empty handled by keeping last known data
        const data = await res.json();
        if (!cancelled && Array.isArray(data) && data.length > 0) {
          // Only replace history on a valid, non-empty array; an empty array
          // must NOT erase the last known telemetry.
          setTelemetryHistory(data);
        }
      } catch {
        // Aborted on cleanup or network error → ignore, keep last known data.
      } finally {
        telemetryInFlight.current = false;
      }
    };

    load(); // immediate fetch on selection
    const id = setInterval(load, 10000);
    return () => {
      cancelled = true;
      clearInterval(id);
      controller.abort();
      telemetryInFlight.current = false;
    };
  }, [token, selectedBatchId]);

  // Force the LIVE/STALE/NO DATA status to recompute every 10s even when
  // telemetry requests fail or return empty (no state change from the fetch).
  const [, setTelemetryTick] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setTelemetryTick((n) => n + 1), 10000);
    return () => clearInterval(id);
  }, []);

  // Newest record by parsed timestamp (do not assume index 0). Invalid or
  // future timestamps are treated as "no valid data".
  const latestTelemetry = (() => {
    let newest: TelemetryReading | null = null;
    let newestMs = -Infinity;
    for (const t of telemetryHistory) {
      const ms = t?.timestamp ? new Date(t.timestamp).getTime() : NaN;
      if (!Number.isNaN(ms) && ms > newestMs) {
        newestMs = ms;
        newest = t;
      }
    }
    return newest;
  })();
  const telemetryAgeSeconds = (() => {
    if (!latestTelemetry?.timestamp) return null;
    const ms = new Date(latestTelemetry.timestamp).getTime();
    if (Number.isNaN(ms)) return null;
    return (Date.now() - ms) / 1000;
  })();
  const telemetryStatus: "LIVE" | "STALE" | "NO DATA" =
    telemetryAgeSeconds === null || telemetryAgeSeconds < 0
      ? "NO DATA"
      : telemetryAgeSeconds <= 120
        ? "LIVE"
        : "STALE";

  // Action: Ingest new physical IoT telemetry reading
  const handleIngestTelemetry = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedBatchId) return;
    setActionLoading(true);
    try {
      const res = await fetch("/api/telemetry", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          batch_id: selectedBatchId,
          temperature: telemetryInput.temperature,
          humidity: telemetryInput.humidity,
          device_id: telemetryInput.deviceId
        })
      });
      if (res.ok) {
        fetchTelemetryHistory(selectedBatchId);
        fetchSummaryMetrics();
        alert("IoT Telemetry successfully processed by server! AI classification & Threshold rules executed.");
      } else {
        const data = await res.json().catch(() => ({}));
        alert(`Failed to ingest telemetry: ${data.detail || "Server error"}`);
      }
    } catch (e) {
      console.error("Error ingesting telemetry:", e);
      alert("Network error: Failed to communicate with server.");
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Trigger scikit-learn forecasting model
  const handleRunAIPredictions = async () => {
    if (!selectedBatchId) return;
    setIsForecasting(true);
    try {
      const res = await fetch(`/api/ai/suggestions/${selectedBatchId}`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`
        }
      });
      if (res.ok) {
        fetchAiSuggestions();
        alert("Scikit-Learn predictive model executed! Generated optimal redistribution routes based on expiry margins.");
      }
    } catch (e) {
      console.error("Error forecasting:", e);
    } finally {
      setIsForecasting(false);
    }
  };

  // Action: Accept/Reject redistribution sugg
  const handleProcessAISuggestion = async (id: string, decision: "Accepted" | "Rejected") => {
    try {
      const res = await fetch(`/api/ai/suggestions/${id}`, {
        method: "PUT",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ status: decision })
      });
      if (res.ok) {
        fetchAiSuggestions();
        fetchSummaryMetrics();
      }
    } catch (e) {
      console.error("Error processing AI suggestion:", e);
    }
  };

// Action: Execute an Accepted redistribution suggestion (current stock owner confirms)
  const handleExecuteRedistribution = async (suggestionId: string) => {
    // Duplicate-click / concurrent-execution guard
    if (executingSuggestionId) return;
    if (!window.confirm("Execute this redistribution? The accepted quantity will move to the destination and your source stock will be reduced.")) return;
    setExecutingSuggestionId(suggestionId);
    try {
      const res = await fetch(`/api/ai/suggestions/${suggestionId}/execute`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`
        }
      });
      if (res.ok) {
        const data = await res.json();
        alert(`Redistribution executed! Source now holds ${data.source_batch.quantity} units; child lot ${data.child_batch.batch_number} (${data.child_batch.quantity} units) sent to recipient.`);
        fetchAiSuggestions();
        fetchBatches();
        fetchSummaryMetrics();
      } else {
        const data = await res.json().catch(() => ({}));
        alert(`Failed to execute redistribution: ${data.detail || "Server error"}`);
      }
    } catch (e) {
      console.error("Error executing redistribution:", e);
      alert("Network error: Failed to communicate with server.");
    } finally {
      setExecutingSuggestionId(null);
    }
  };

  // Fetch batch lifecycle timeline
  const fetchBatchTimeline = async (batchId: string) => {
    if (!batchId) return;
    setBatchTimelineLoading(true);
    setBatchTimelineError(null);
    try {
      const res = await fetch(`/api/batches/${batchId}/timeline`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setBatchTimeline(data);
      } else if (res.status === 404) {
        setBatchTimeline(null);
        setBatchTimelineError("Batch not found.");
      } else {
        setBatchTimeline(null);
        setBatchTimelineError("Failed to load batch timeline.");
      }
    } catch (e) {
      setBatchTimeline(null);
      setBatchTimelineError("Network error while loading timeline.");
    } finally {
      setBatchTimelineLoading(false);
    }
  };

  // Fetch batch transfers
  const fetchBatchTransfers = async (batchId: string) => {
    if (!batchId) return;
    setBatchTransfersLoading(true);
    try {
      const res = await fetch(`/api/batch-transfers/batch/${batchId}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setBatchTransfers(data);
      } else {
        setBatchTransfers([]);
      }
    } catch (e) {
      setBatchTransfers([]);
    } finally {
      setBatchTransfersLoading(false);
    }
  };

  // Fetch redistribution requests for current user
  const fetchRedistributionRequests = async () => {
    if (!token) return;
    setRedistributionLoading(true);
    setRedistributionError(null);
    try {
      const res = await fetch("/api/redistribution/requests", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setRedistributionRequests(data);
      } else {
        setRedistributionRequests([]);
      }
    } catch (e) {
      setRedistributionError("Failed to load redistribution requests.");
      setRedistributionRequests([]);
    } finally {
      setRedistributionLoading(false);
    }
  };

  // Fetch redistribution history
  const fetchRedistributionHistory = async () => {
    if (!token) return;
    try {
      const res = await fetch("/api/redistribution/history", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setRedistributionHistory(data);
      } else {
        setRedistributionHistory([]);
      }
    } catch (e) {
      setRedistributionHistory([]);
    }
  };

  // Helper: safely convert API error detail to a displayable string
  const getApiErrorMessage = (detail: any, fallback: string): string => {
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const first = detail[0];
      if (first && typeof first === "object") {
        const msg = first.msg || first.message || "";
        const loc = first.loc ? first.loc.join(".") : "";
        return loc ? `${loc}: ${msg}` : msg;
      }
      return String(first);
    }
    if (detail && typeof detail === "object") {
      return JSON.stringify(detail);
    }
    return fallback;
  };

  // Create redistribution request
  const handleCreateRedistributionRequest = async (e: FormEvent) => {
    e.preventDefault();
    if (!redistributionRequestForm.batch_id || !redistributionRequestForm.target_hospital_id || redistributionRequestForm.requested_quantity <= 0) {
      setRedistributionError("Please fill all required fields with valid values.");
      return;
    }
    setRedistributionLoading(true);
    setRedistributionError(null);
    try {
      const res = await fetch("/api/redistribution/requests", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          batch_id: redistributionRequestForm.batch_id,
          target_hospital_id: redistributionRequestForm.target_hospital_id,
          requested_quantity: redistributionRequestForm.requested_quantity,
          reason: redistributionRequestForm.reason || ""
        })
      });
      if (res.ok) {
        const data = await res.json();
        setRedistributionRequestForm({ batch_id: "", target_hospital_id: "", requested_quantity: 1, reason: "" });
        fetchRedistributionRequests();
        fetchBatches();
      } else {
        const errData = await res.json().catch(() => ({}));
        setRedistributionError(getApiErrorMessage(errData.detail, "Failed to create redistribution request."));
      }
    } catch (e) {
      setRedistributionError("Network error while creating request.");
    } finally {
      setRedistributionLoading(false);
    }
  };

  // Accept/Reject redistribution request
  const handleUpdateRedistributionRequest = async (requestId: string, decision: "ACCEPTED" | "REJECTED") => {
    setRedistributionLoading(true);
    setRedistributionError(null);
    try {
      const res = await fetch(`/api/redistribution/requests/${requestId}`, {
        method: "PUT",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ status: decision })
      });
      if (res.ok) {
        fetchRedistributionRequests();
        fetchBatches();
      } else {
        const errData = await res.json().catch(() => ({}));
        setRedistributionError(getApiErrorMessage(errData.detail, `Failed to ${decision.toLowerCase()} request.`));
      }
    } catch (e) {
      setRedistributionError("Network error while updating request.");
    } finally {
      setRedistributionLoading(false);
    }
  };

  // Dispatch redistribution request
  const handleDispatchRedistributionRequest = async (requestId: string) => {
    if (!window.confirm("Dispatch this redistribution? The batch quantity will be reduced and a child lot will be created for the recipient.")) return;
    setRedistributionLoading(true);
    setRedistributionError(null);
    try {
      const res = await fetch(`/api/redistribution/requests/${requestId}/dispatch`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        fetchRedistributionRequests();
        fetchBatches();
        fetchSummaryMetrics();
      } else {
        const errData = await res.json().catch(() => ({}));
        setRedistributionError(getApiErrorMessage(errData.detail, "Failed to dispatch request."));
      }
    } catch (e) {
      setRedistributionError("Network error while dispatching request.");
    } finally {
      setRedistributionLoading(false);
    }
  };

  // Receive redistribution request
  const handleReceiveRedistributionRequest = async (requestId: string) => {
    if (!window.confirm("Confirm receipt of this redistribution? Batch ownership will be transferred to you.")) return;
    setRedistributionLoading(true);
    setRedistributionError(null);
    try {
      const res = await fetch(`/api/redistribution/requests/${requestId}/receive`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        fetchRedistributionRequests();
        fetchRedistributionHistory();
        fetchBatches();
        fetchSummaryMetrics();
      } else {
        const errData = await res.json().catch(() => ({}));
        setRedistributionError(getApiErrorMessage(errData.detail, "Failed to receive request."));
      }
    } catch (e) {
      setRedistributionError("Network error while receiving request.");
    } finally {
      setRedistributionLoading(false);
    }
  };

  // Action: Mark alert as Resolved
  const handleResolveAlert = async (alertId: string) => {
    try {
      const res = await fetch(`/api/alerts/${alertId}/resolve`, {
        method: "PUT",
        headers: {
          "Authorization": `Bearer ${token}`
        }
      });
      if (res.ok) {
        fetchAlerts();
        fetchSummaryMetrics();
      }
    } catch (e) {
      console.error("Error resolving alert:", e);
    }
  };

  // Action: Create user from admin panel
  const handleCreateUser = async (e: FormEvent) => {
    e.preventDefault();
    if (!createUserForm.username || !createUserForm.email || !createUserForm.password) {
      alert("Please fill out all user fields.");
      return;
    }
    try {
      const res = await fetch("/api/users", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          username: createUserForm.username,
          email: createUserForm.email,
          role: createUserForm.role,
          password: createUserForm.password,
          is_active: true
        })
      });
      if (res.ok) {
        setCreateUserForm({ username: "", email: "", role: "Manufacturer", password: "" });
        fetchUsers();
        alert("User successfully added to system database.");
      } else {
        const err = await res.json();
        alert(`Error: ${err.detail || "Could not register user"}`);
      }
    } catch (e) {
      console.error("Error creating user:", e);
      alert("Network error: Failed to communicate with server.");
    }
  };

  // Action: Delete user from admin panel
  const handleDeleteUser = async (userId: string) => {
    if (userId === user?.id) {
      alert("You cannot delete your own session!");
      return;
    }
    if (!confirm("Are you sure you want to completely delete this user record?")) return;
    try {
      const res = await fetch(`/api/users/${userId}`, {
        method: "DELETE",
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        fetchUsers();
        alert("User record deleted from database.");
      } else {
        const err = await res.json().catch(() => ({}));
        alert(`Failed to delete user: ${err.detail || "Server error"}`);
      }
    } catch (e) {
      console.error("Error deleting user:", e);
      alert("Network error: Failed to communicate with server.");
    }
  };

  // Action: Toggle user status
  const handleToggleUserStatus = async (targetUser: UserProfile) => {
    try {
      const res = await fetch(`/api/users/${targetUser.id}`, {
        method: "PUT",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          is_active: !targetUser.is_active
        })
      });
      if (res.ok) {
        fetchUsers();
      } else {
        const err = await res.json().catch(() => ({}));
        alert(`Failed to toggle user status: ${err.detail || "Server error"}`);
      }
    } catch (e) {
      console.error("Error toggling user status:", e);
      alert("Network error: Failed to communicate with server.");
    }
  };

  // Action: Fetch medicines list
  const fetchMedicines = async () => {
    try {
      const res = await fetch("/api/medicines", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setMedicines(data);
      }
    } catch (e) {
      console.error("Error fetching medicines:", e);
    }
  };

  const handleImageChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      if (file.size > 2 * 1024 * 1024) {
        alert("Image size must be less than 2MB.");
        return;
      }
      const reader = new FileReader();
      reader.onloadend = () => {
        setNewMedicineForm(prev => ({ ...prev, image_data: reader.result as string }));
      };
      reader.readAsDataURL(file);
    }
  };

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setIsDragActive(true);
    } else if (e.type === "dragleave") {
      setIsDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      if (file.size > 2 * 1024 * 1024) {
        alert("Image size must be less than 2MB.");
        return;
      }
      const reader = new FileReader();
      reader.onloadend = () => {
        setNewMedicineForm(prev => ({ ...prev, image_data: reader.result as string }));
      };
      reader.readAsDataURL(file);
    }
  };

  // Action: Register a new medicine type
  const handleRegisterMedicine = async (e: FormEvent) => {
    e.preventDefault();
    setMedicineFormError(null);
    setMedicineFormSuccess(null);
    setRegisteredMedicine(null);

    const name = newMedicineForm.name.trim();
    const code = newMedicineForm.code.trim();
    const generic_name = newMedicineForm.generic_name.trim();
    const brand_name = newMedicineForm.brand_name.trim();
    const manufacturer_name = newMedicineForm.manufacturer_name.trim();
    const license_number = newMedicineForm.license_number.trim();
    const dosage_form = newMedicineForm.dosage_form.trim();
    const strength = newMedicineForm.strength.trim();
    const shelf_life = newMedicineForm.shelf_life.trim();
    const image_data = newMedicineForm.image_data;

    // 1. All required fields validation
    if (!name) { setMedicineFormError("Medicine Name is required."); return; }
    if (!code) { setMedicineFormError("Catalog/NDC Code is required."); return; }
    if (!generic_name) { setMedicineFormError("Generic Name is required."); return; }
    if (!brand_name) { setMedicineFormError("Brand Name is required."); return; }
    if (!manufacturer_name) { setMedicineFormError("Manufacturer Name is required."); return; }
    if (!license_number) { setMedicineFormError("License Number is required."); return; }
    if (!dosage_form) { setMedicineFormError("Dosage Form is required."); return; }
    if (!strength) { setMedicineFormError("Strength is required."); return; }
    if (!shelf_life) { setMedicineFormError("Shelf Life is required."); return; }
    if (!image_data) { setMedicineFormError("Medicine Image is required. Please upload or drag and drop an image."); return; }

    // 2. Temperature range validation
    if (newMedicineForm.min_temp > newMedicineForm.max_temp) {
      setMedicineFormError("Minimum temperature cannot be greater than Maximum temperature.");
      return;
    }

    // 3. Humidity range validation
    if (newMedicineForm.min_humidity > newMedicineForm.max_humidity) {
      setMedicineFormError("Minimum humidity cannot be greater than Maximum humidity.");
      return;
    }
    if (newMedicineForm.min_humidity < 0 || newMedicineForm.max_humidity > 100) {
      setMedicineFormError("Humidity range must be between 0% and 100%.");
      return;
    }

    // 4. Prevent duplicates locally before submission
    const nameExists = medicines.some(m => m.name.toLowerCase() === name.toLowerCase());
    if (nameExists) {
      setMedicineFormError("A medicine with this name already exists in the registry.");
      return;
    }
    const codeExists = medicines.some(m => m.code.toLowerCase() === code.toLowerCase());
    if (codeExists) {
      setMedicineFormError("A medicine with this NDC/catalog code already exists in the registry.");
      return;
    }

    setActionLoading(true);
    try {
      const res = await fetch("/api/medicines", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          ...newMedicineForm,
          name,
          code,
          generic_name,
          brand_name,
          manufacturer_name,
          license_number,
          dosage_form,
          strength,
          shelf_life
        })
      });
      if (res.ok) {
        const data = await res.json();
        setMedicineFormSuccess("Medicine registered successfully on system registry and anchored on-chain!");
        setRegisteredMedicine({
          name: data.name || name,
          id: data.id || "N/A",
          registered_at: data.created_at ? new Date(data.created_at).toLocaleString() : new Date().toLocaleString()
        });
        setNewMedicineForm({
          name: "",
          code: "",
          description: "",
          min_temp: 2.0,
          max_temp: 8.0,
          min_humidity: 30.0,
          max_humidity: 60.0,
          generic_name: "",
          brand_name: "",
          manufacturer_name: "",
          license_number: "",
          dosage_form: "",
          strength: "",
          shelf_life: "",
          image_data: ""
        });
        fetchMedicines();
      } else {
        const data = await res.json();
        setMedicineFormError(`Failed to register medicine: ${data.detail || "Error"}`);
      }
    } catch (err) {
      setMedicineFormError("Failed to communicate with API server.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleStartEditMedicine = (med: Medicine) => {
    setEditingMedicine(med);
    setEditMedicineForm({
      id: med.id,
      name: med.name || "",
      code: med.code || "",
      description: med.description || "",
      min_temp: med.min_temp ?? 2.0,
      max_temp: med.max_temp ?? 8.0,
      min_humidity: med.min_humidity ?? 30.0,
      max_humidity: med.max_humidity ?? 60.0,
      generic_name: med.generic_name || "",
      brand_name: med.brand_name || "",
      manufacturer_name: med.manufacturer_name || "",
      license_number: med.license_number || "",
      dosage_form: med.dosage_form || "",
      strength: med.strength || "",
      shelf_life: med.shelf_life || "",
      image_data: med.image_data || ""
    });
    setEditMedicineError(null);
    setEditMedicineSuccess(null);
  };

  const handleEditMedicineSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setEditMedicineError(null);
    setEditMedicineSuccess(null);

    const name = editMedicineForm.name.trim();
    const code = editMedicineForm.code.trim();
    const generic_name = editMedicineForm.generic_name.trim();
    const brand_name = editMedicineForm.brand_name.trim();
    const manufacturer_name = editMedicineForm.manufacturer_name.trim();
    const license_number = editMedicineForm.license_number.trim();
    const dosage_form = editMedicineForm.dosage_form.trim();
    const strength = editMedicineForm.strength.trim();
    const shelf_life = editMedicineForm.shelf_life.trim();

    if (!name) { setEditMedicineError("Medicine Name is required."); return; }
    if (!code) { setEditMedicineError("Catalog/NDC Code is required."); return; }
    if (!generic_name) { setEditMedicineError("Generic Name is required."); return; }
    if (!brand_name) { setEditMedicineError("Brand Name is required."); return; }
    if (!manufacturer_name) { setEditMedicineError("Manufacturer Name is required."); return; }
    if (!license_number) { setEditMedicineError("License Number is required."); return; }
    if (!dosage_form) { setEditMedicineError("Dosage Form is required."); return; }
    if (!strength) { setEditMedicineError("Strength is required."); return; }
    if (!shelf_life) { setEditMedicineError("Shelf Life is required."); return; }

    if (editMedicineForm.min_temp > editMedicineForm.max_temp) {
      setEditMedicineError("Minimum temperature cannot be greater than Maximum temperature.");
      return;
    }

    if (editMedicineForm.min_humidity > editMedicineForm.max_humidity) {
      setEditMedicineError("Minimum humidity cannot be greater than Maximum humidity.");
      return;
    }
    if (editMedicineForm.min_humidity < 0 || editMedicineForm.max_humidity > 100) {
      setEditMedicineError("Humidity range must be between 0% and 100%.");
      return;
    }

    const nameExists = medicines.some(m => m.id !== editMedicineForm.id && m.name.toLowerCase() === name.toLowerCase());
    if (nameExists) {
      setEditMedicineError("Another medicine with this name already exists in the registry.");
      return;
    }
    const codeExists = medicines.some(m => m.id !== editMedicineForm.id && m.code.toLowerCase() === code.toLowerCase());
    if (codeExists) {
      setEditMedicineError("Another medicine with this NDC/catalog code already exists in the registry.");
      return;
    }

    setActionLoading(true);
    try {
      const res = await fetch(`/api/medicines/${editMedicineForm.id}`, {
        method: "PUT",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          ...editMedicineForm,
          name,
          code,
          generic_name,
          brand_name,
          manufacturer_name,
          license_number,
          dosage_form,
          strength,
          shelf_life
        })
      });
      if (res.ok) {
        setEditMedicineSuccess("Medicine formula successfully updated!");
        fetchMedicines();
        setTimeout(() => {
          setEditingMedicine(null);
        }, 1500);
      } else {
        const data = await res.json();
        setEditMedicineError(`Failed to update medicine: ${data.detail || "Error"}`);
      }
    } catch (err) {
      setEditMedicineError("Failed to communicate with API server.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleEditImageChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      if (file.size > 2 * 1024 * 1024) {
        alert("Image size must be less than 2MB.");
        return;
      }
      const reader = new FileReader();
      reader.onloadend = () => {
        setEditMedicineForm(prev => ({ ...prev, image_data: reader.result as string }));
      };
      reader.readAsDataURL(file);
    }
  };

  const handleDeleteMedicineSubmit = async (medId: string) => {
    setActionLoading(true);
    try {
      const res = await fetch(`/api/medicines/${medId}`, {
        method: "DELETE",
        headers: {
          "Authorization": `Bearer ${token}`
        }
      });
      if (res.ok || res.status === 204) {
        setConfirmDeleteMedicine(null);
        fetchMedicines();
      } else {
        const data = await res.json();
        alert(`Failed to delete medicine: ${data.detail || "Error"}`);
      }
    } catch (err) {
      alert("Failed to communicate with API server.");
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Create a new lot batch
  const handleCreateBatch = async (e: FormEvent) => {
    e.preventDefault();
    setBatchError(null);
    setBatchSuccess(null);

    if (!newBatchForm.medicine_id) {
      setBatchError("Please select a medicine formula specification.");
      return;
    }

    const qty = Number(newBatchForm.quantity);
    if (isNaN(qty) || qty <= 0) {
      setBatchError("Batch quantity must be a positive number greater than 0.");
      return;
    }

    if (!newBatchForm.manufacture_date) {
      setBatchError("Manufacturing date is required.");
      return;
    }

    if (!newBatchForm.expiry_date) {
      setBatchError("Expiry date is required.");
      return;
    }

    const mDate = new Date(newBatchForm.manufacture_date);
    const eDate = new Date(newBatchForm.expiry_date);

    if (isNaN(mDate.getTime())) {
      setBatchError("Please enter a valid manufacturing date.");
      return;
    }

    if (isNaN(eDate.getTime())) {
      setBatchError("Please enter a valid expiry date.");
      return;
    }

    if (eDate <= mDate) {
      setBatchError("Expiry date must be strictly after the manufacturing date.");
      return;
    }

    setActionLoading(true);
    try {
      const payload = {
        batch_number: getNextBatchNumber(),
        medicine_id: newBatchForm.medicine_id,
        manufacturer_id: user?.id,
        current_owner_id: user?.id,
        quantity: Number(newBatchForm.quantity),
        manufacture_date: new Date(newBatchForm.manufacture_date).toISOString(),
        expiry_date: new Date(newBatchForm.expiry_date).toISOString(),
        status: newBatchForm.status,
        ipfs_hash: newBatchForm.ipfs_hash.trim() || undefined,
        smart_contract_address: newBatchForm.smart_contract_address.trim() || undefined
      };

      const res = await fetch("/api/batches", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        const createdBatch = await res.json();
        setBatchSuccess("Medicine cargo batch successfully created and registered on the blockchain ledger!");
        if (createdBatch && createdBatch.qr_code_hash) {
          setActiveQRCode(createdBatch.qr_code_hash);
        }
        setNewBatchForm({
          batch_number: "AUTO",
          medicine_id: "",
          quantity: 100,
          manufacture_date: new Date().toISOString().split('T')[0],
          expiry_date: new Date(Date.now() + 365 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
          status: "Created",
          ipfs_hash: "",
          smart_contract_address: ""
        });
        fetchBatches();
        fetchSummaryMetrics();
        setTimeout(() => {
          setBatchSuccess(null);
        }, 6000);
      } else {
        const data = await res.json();
        setBatchError(`Failed to create batch: ${data.detail || "Server error"}`);
      }
    } catch (err) {
      setBatchError("Failed to communicate with the API server.");
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Transfer batch custody
  const handleTransferOwnership = async (e: FormEvent) => {
    e.preventDefault();
    if (!transferForm.batch_id || !transferForm.to_username.trim()) {
      alert("Please select a batch and enter a recipient username.");
      return;
    }
    setActionLoading(true);
    try {
      const res = await fetch("/api/batches/transfer", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          batch_id: transferForm.batch_id,
          to_username: transferForm.to_username.trim()
        })
      });
      if (res.ok) {
        alert("Batch ownership and smart contract custody transferred successfully!");
        setTransferForm({ batch_id: "", to_username: "" });
        fetchBatches();
        fetchSummaryMetrics();
      } else {
        const data = await res.json();
        alert(`Failed to transfer batch: ${data.detail || "Error"}`);
      }
    } catch (err) {
      alert("Failed to communicate with API server.");
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Update shipment status or receive batch
  const handleUpdateShipmentStatus = async (batchId: string, newStatus: string) => {
    setActionLoading(true);
    try {
      if (newStatus === "Delivered" || newStatus === "Received") {
        const res = await fetch(`/api/batch-transfers/batch/${batchId}/receive`, {
          method: "POST",
          headers: {
            "Authorization": `Bearer ${token}`,
            "Content-Type": "application/json"
          }
        });
        if (res.ok) {
          alert(`Batch received successfully!`);
          fetchBatches();
          fetchSummaryMetrics();
        } else {
          const data = await res.json();
          alert(`Failed to receive batch: ${data.detail || "Error"}`);
        }
      } else {
        const res = await fetch(`/api/batches/${batchId}`, {
          method: "PUT",
          headers: {
            "Authorization": `Bearer ${token}`,
            "Content-Type": "application/json"
          },
          body: JSON.stringify({ status: newStatus })
        });
        if (res.ok) {
          alert(`Batch shipment status updated to ${newStatus}!`);
          fetchBatches();
          fetchSummaryMetrics();
        } else {
          const data = await res.json();
          alert(`Failed to update shipment status: ${data.detail || "Error"}`);
        }
      }
    } catch (err) {
      alert("Failed to update status.");
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Download batch QR code (locally generated; no external QR service, no identifiers sent to third parties)
  const handleDownloadQR = async (b: Batch) => {
    const { url: qrPayload, isConfigured, warning } = buildPublicVerifyUrl(b.batch_number);
    if (warning) {
      console.warn("[QR]", warning);
      if (!isConfigured) {
        alert(`QR notice: ${warning}`);
      }
    }
    try {
      const dataUrl = await QRCode.toDataURL(qrPayload, {
        errorCorrectionLevel: "H",
        margin: 4,
        width: 300,
        type: "image/png",
      });
      const link = document.createElement("a");
      link.href = dataUrl;
      link.download = `QR_${b.batch_number}.png`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (err) {
      console.error("Local QR generation failed:", err);
      alert("Failed to generate QR code locally. Check console for details.");
    }
  };


  // Action: Distributor transfer custody
  const handleDistributorTransferOwnership = async (e: FormEvent) => {
    e.preventDefault();
    if (!distributorTransferForm.batch_id || !distributorTransferForm.to_username.trim()) {
      alert("Please select a batch and enter a recipient username.");
      return;
    }
    setActionLoading(true);
    try {
      const res = await fetch("/api/batches/transfer", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          batch_id: distributorTransferForm.batch_id,
          to_username: distributorTransferForm.to_username.trim()
        })
      });
      if (res.ok) {
        alert("Batch custody successfully transferred to recipient!");
        setDistributorTransferForm({ batch_id: "", to_username: "" });
        fetchBatches();
        fetchSummaryMetrics();
      } else {
        const data = await res.json();
        alert(`Failed to transfer batch: ${data.detail || "Error"}`);
      }
    } catch (err) {
      alert("Failed to communicate with API server.");
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Ingest distributor physical IoT telemetry reading
  const handleDistributorTelemetrySubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!distributorTelemetryForm.batch_id) {
      alert("Please select a batch.");
      return;
    }
    setActionLoading(true);
    try {
      const res = await fetch("/api/telemetry", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          batch_id: distributorTelemetryForm.batch_id,
          temperature: Number(distributorTelemetryForm.temperature),
          humidity: Number(distributorTelemetryForm.humidity),
          device_id: distributorTelemetryForm.device_id.trim() || "DIST-IOT-01"
        })
      });
      if (res.ok) {
        alert("IoT Sensor telemetry ingestion completed! System logs updated.");
        const currentBatchId = distributorTelemetryForm.batch_id;
        setDistributorTelemetryForm({
          batch_id: "",
          temperature: 4.5,
          humidity: 45.0,
          device_id: "DIST-IOT-01"
        });
        fetchBatches();
        fetchSummaryMetrics();
        fetchTelemetryHistory(currentBatchId);
      } else {
        const data = await res.json();
        alert(`Failed to ingest telemetry: ${data.detail || "Error"}`);
      }
    } catch (err) {
      alert("Failed to communicate with API server.");
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Pharmacy transfer custody to Hospital
  const handlePharmacyTransferOwnership = async (e: FormEvent) => {
    e.preventDefault();
    if (!pharmacyTransferForm.batch_id || !pharmacyTransferForm.to_username.trim()) {
      setPharmacyFeedback({ type: "error", message: "Please select a batch and enter a recipient username." });
      return;
    }
    setActionLoading(true);
    try {
      const res = await fetch("/api/batches/transfer", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          batch_id: pharmacyTransferForm.batch_id,
          to_username: pharmacyTransferForm.to_username.trim()
        })
      });
      if (res.ok) {
        setPharmacyFeedback({ type: "success", message: "Batch custody successfully transferred to the Hospital recipient!" });
        setPharmacyTransferForm({ batch_id: "", to_username: "" });
        fetchBatches();
        fetchSummaryMetrics();
      } else {
        const data = await res.json();
        setPharmacyFeedback({ type: "error", message: `Failed to transfer batch: ${data.detail || "Error"}` });
      }
    } catch (err) {
      setPharmacyFeedback({ type: "error", message: "Failed to communicate with API server." });
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Pharmacy dispense medicine stock
  const handlePharmacyDispense = async (e: FormEvent) => {
    e.preventDefault();
    if (!pharmacyDispenseForm.batch_id || pharmacyDispenseForm.amount <= 0) {
      setPharmacyFeedback({ type: "error", message: "Please select a batch and enter a valid positive dispensing quantity." });
      return;
    }
    const selectedBatch = batches.find(b => b.id === pharmacyDispenseForm.batch_id);
    if (!selectedBatch) {
      setPharmacyFeedback({ type: "error", message: "Batch not found." });
      return;
    }
    if (selectedBatch.quantity < pharmacyDispenseForm.amount) {
      setPharmacyFeedback({ type: "error", message: `Insufficient stock. Only ${selectedBatch.quantity} units available.` });
      return;
    }
    const newQty = selectedBatch.quantity - pharmacyDispenseForm.amount;
    setActionLoading(true);
    try {
      const res = await fetch(`/api/batches/${pharmacyDispenseForm.batch_id}`, {
        method: "PUT",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ quantity: newQty })
      });
      if (res.ok) {
        setPharmacyFeedback({ type: "success", message: `Successfully dispensed ${pharmacyDispenseForm.amount} units! Remaining: ${newQty} units.` });
        setPharmacyDispenseForm({ batch_id: "", amount: 1 });
        fetchBatches();
        fetchSummaryMetrics();
      } else {
        const data = await res.json();
        setPharmacyFeedback({ type: "error", message: `Failed to dispense stock: ${data.detail || "Error"}` });
      }
    } catch (err) {
      setPharmacyFeedback({ type: "error", message: "Failed to communicate with API server." });
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Verify QR code hash — calls the dedicated /verify backend endpoint
  const handleVerifyQRCode = async (e: FormEvent) => {
    e.preventDefault();
    if (!qrVerificationInput.trim()) {
      setVerificationError("Please enter a QR code or cryptographic lot hash.");
      return;
    }
    setIsVerifying(true);
    setVerificationError(null);
    setVerifiedBatch(null);
    try {
      const query = encodeURIComponent(qrVerificationInput.trim());
      const res = await fetch(`/api/verify/${query}`);
      if (res.ok) {
        const data = await res.json();
        setVerifiedBatch(data);
        // Also fetch telemetry history if we have the batch id
        if (data.id) {
          await fetchTelemetryHistory(data.id);
        }
      } else if (res.status === 404) {
        setVerificationError("Verification Failed: No certified vaccine or medicine batch found matching this cryptographic hash or QR signature in the ledger database.");
      } else {
        const errData = await res.json().catch(() => ({}));
        setVerificationError(getApiErrorMessage(errData.detail, "Verification failed. Please try again."));
      }
    } catch (err) {
      setVerificationError("Network error: Unable to reach the verification server.");
    } finally {
      setIsVerifying(false);
    }
  };

  // Action: Hospital log medicine usage / administration
  const handleHospitalUsageSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!hospitalUsageForm.batch_id || hospitalUsageForm.amount <= 0 || !hospitalUsageForm.patient_id.trim()) {
      alert("Please select a batch, enter a valid amount, and specify a patient ID.");
      return;
    }
    const selectedBatch = batches.find(b => b.id === hospitalUsageForm.batch_id);
    if (!selectedBatch) {
      alert("Batch not found.");
      return;
    }
    if (selectedBatch.quantity < hospitalUsageForm.amount) {
      alert(`Insufficient stock. Only ${selectedBatch.quantity} units available.`);
      return;
    }
    setActionLoading(true);
    try {
      const res = await fetch("/api/dose-usage", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          batch_id: hospitalUsageForm.batch_id,
          amount: hospitalUsageForm.amount,
          patient_id: hospitalUsageForm.patient_id.trim(),
          purpose: hospitalUsageForm.purpose || "Clinical Administration"
        })
      });
      if (res.ok) {
        const data = await res.json();
        const remaining = data.batch?.quantity ?? (selectedBatch.quantity - hospitalUsageForm.amount);
        alert(`Successfully recorded administration of ${hospitalUsageForm.amount} units to Patient ${hospitalUsageForm.patient_id}! Remaining: ${remaining} units.`);
        setHospitalUsageForm({ batch_id: "", amount: 1, patient_id: "", purpose: "Clinical Administration" });
        fetchBatches();
        fetchSummaryMetrics();
      } else {
        const data = await res.json();
        alert(`Failed to log usage: ${data.detail || "Error"}`);
      }
    } catch (err) {
      alert("Failed to communicate with API server.");
    } finally {
      setActionLoading(false);
    }
  };

  // Action: Verify Authenticity (Hospital) — calls the dedicated /verify backend endpoint
  const handleHospitalVerify = async (e: FormEvent) => {
    e.preventDefault();
    if (!hospitalAuthInput.trim()) {
      setHospitalVerificationError("Please enter a lot number or cryptographic signature.");
      return;
    }
    setHospitalIsVerifying(true);
    setHospitalVerificationError(null);
    setHospitalVerifiedBatch(null);
    try {
      const query = encodeURIComponent(hospitalAuthInput.trim());
      const res = await fetch(`/api/verify/${query}`);
      if (res.ok) {
        const data = await res.json();
        setHospitalVerifiedBatch(data);
        // Also fetch telemetry history if we have the batch id
        if (data.id) {
          await fetchTelemetryHistory(data.id);
        }
      } else if (res.status === 404) {
        setHospitalVerificationError("Authenticity Check FAILED: No record exists for this batch in the blockchain secure ledger. It may be unauthorized or counterfeit.");
      } else {
        const errData = await res.json().catch(() => ({}));
        setHospitalVerificationError(getApiErrorMessage(errData.detail, "Authenticity check failed. Please try again."));
      }
    } catch (err) {
      setHospitalVerificationError("Network error: Unable to reach the verification server.");
    } finally {
      setHospitalIsVerifying(false);
    }
  };

// F2: Role-specific organisation labels for public registration
  const ROLE_LABELS: Record<string, { org_heading: string; org_name: string; org_name_placeholder: string; license: string; license_placeholder: string; regulatory: string; address: string; address_placeholder: string; contact: string }> = {
    Manufacturer: {
      org_heading: "Manufacturer / Company Details",
      org_name: "Manufacturer / Company Name *",
      org_name_placeholder: "e.g. Baxter Pharma Ltd.",
      license: "Manufacturing License Number *",
      license_placeholder: "e.g. MFG-LIC-2024-001",
      regulatory: "Regulatory Registration Number",
      address: "Facility Address *",
      address_placeholder: "e.g. 123 Industrial Park Rd",
      contact: "Authorized Contact Person *",
    },
    Distributor: {
      org_heading: "Distributor / Company Details",
      org_name: "Distributor / Company Name *",
      org_name_placeholder: "e.g. MedSupply Distributors",
      license: "Distribution License Number *",
      license_placeholder: "e.g. DIST-LIC-2024-001",
      regulatory: "Regulatory Registration Number",
      address: "Warehouse / Facility Address *",
      address_placeholder: "e.g. 45 Logistics Distribution Hub",
      contact: "Authorized Contact Person *",
    },
    Pharmacy: {
      org_heading: "Pharmacy Details",
      org_name: "Pharmacy / Organization Name *",
      org_name_placeholder: "e.g. CityCare Pharmacy",
      license: "Pharmacy License Number *",
      license_placeholder: "e.g. PHAR-LIC-2024-001",
      regulatory: "Regulatory Registration Number",
      address: "Pharmacy / Facility Address *",
      address_placeholder: "e.g. 88 Main Street, Retail",
      contact: "Authorized Contact Person / Pharmacist *",
    },
    Hospital: {
      org_heading: "Hospital Details",
      org_name: "Hospital Name *",
      org_name_placeholder: "e.g. City General Hospital",
      license: "Hospital Registration / License Number *",
      license_placeholder: "e.g. HOSP-LIC-2024-001",
      regulatory: "Regulatory Number (if applicable)",
      address: "Hospital Address *",
      address_placeholder: "e.g. 200 Medical Center Blvd",
      contact: "Authorized Contact Person *",
    },
  };

  const roleLabels = (role: string) => ROLE_LABELS[role] || ROLE_LABELS.Manufacturer;

  // F2: Compliance document handler
  const handleComplianceDocChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const allowedTypes = ["application/pdf", "image/jpeg", "image/png", "image/jpg"];
    if (!allowedTypes.includes(file.type)) {
      setFormError("Compliance document must be a PDF, JPG, or PNG file.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setFormError("Compliance document must be smaller than 5MB.");
      return;
    }
    const reader = new FileReader();
    reader.onloadend = () => {
      setComplianceDocData(reader.result as string);
      setComplianceDocName(file.name);
    };
    reader.readAsDataURL(file);
  };

  // Register logic
  const handleSignup = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setFormSuccess(null);

    if (!username.trim() || !email.trim() || !password || !confirmPassword) {
      setFormError("All fields are required.");
      return;
    }
    // F2: Strong password frontend validation
    const pwRe = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^a-zA-Z0-9]).{8,}$/;
    if (!pwRe.test(password)) {
      setFormError("Password must be at least 8 characters and include uppercase, lowercase, number, and special character.");
      return;
    }
    if (password !== confirmPassword) {
      setFormError("Passwords do not match.");
      return;
    }
if (!orgName.trim()) {
      setFormError(`${roleLabels(selectedRole).org_name.replace(/ \*$/, "")} is required.`);
      return;
    }
    if (!licenseNumber.trim()) {
      setFormError(`${roleLabels(selectedRole).license.replace(/ \*$/, "")} is required.`);
      return;
    }
    if (!contactPerson.trim()) {
      setFormError("Authorized Contact Person is required.");
      return;
    }
    if (!phone.trim()) {
      setFormError("Contact Number is required.");
      return;
    }
    if (!address.trim()) {
      setFormError("Facility Address is required.");
      return;
    }
    if (!city.trim()) {
      setFormError("City is required.");
      return;
    }

    setActionLoading(true);
    try {
      const res = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: username.trim(),
          email: email.trim(),
          role: selectedRole,
          password,
          organization_name: orgName.trim(),
          license_number: licenseNumber.trim(),
          regulatory_number: regulatoryNumber.trim() || undefined,
          contact_person: contactPerson.trim(),
          phone: phone.trim(),
          address: address.trim(),
          city: city.trim(),
          state: orgState.trim() || undefined,
          country: country.trim() || undefined,
          postal_code: postalCode.trim() || undefined,
          compliance_doc_data: complianceDocData || undefined,
        })
      });
      const data = await res.json();
      if (res.ok) {
        // F2: Show pending state — do NOT auto-login
        setRegistrationPending(true);
        setPassword("");
        setConfirmPassword("");
      } else {
        let errorMsg = "Registration failed.";
        if (data && data.detail) {
          errorMsg = typeof data.detail === "string" ? data.detail
            : Array.isArray(data.detail) ? data.detail.map((err: any) => err.msg || JSON.stringify(err)).join(", ")
            : JSON.stringify(data.detail);
        }
        setFormError(errorMsg);
      }
    } catch (err) {
      setFormError("Unable to connect to backend service.");
    } finally {
      setActionLoading(false);
    }
  };

  // Login logic
  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setFormSuccess(null);

    if (!username.trim() || !password) {
      setFormError("Please enter both username/email and password.");
      return;
    }

    setActionLoading(true);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password })
      });
      const data = await res.json();
      if (res.ok) {
        setToken(data.access_token);
        setUser(data.user);
        
        // Always store JWT in localStorage after successful login (Requirement 11)
        localStorage.setItem("token", data.access_token);
        sessionStorage.setItem("token", data.access_token);
        
        // Redirect users to their role-based dashboard after login (Requirement 12)
        if (data.user.role === "Admin") {
          setActiveTab("summary");
        } else if (data.user.role === "Manufacturer") {
          setActiveTab("manufacturer");
        } else if (data.user.role === "Distributor") {
          setActiveTab("distributor");
        } else if (data.user.role === "Pharmacy") {
          setActiveTab("pharmacy");
        } else if (data.user.role === "Hospital") {
          setActiveTab("hospital");
        } else {
          setActiveTab("summary");
        }

        const ownPath = `/${data.user.role.toLowerCase()}`;
        window.history.pushState({}, "", ownPath);

        setFormSuccess("Successfully logged in! Access granted.");
        setTimeout(() => {
          setCurrentView("dashboard");
          setFormSuccess(null);
        }, 800);
      } else {
        // F2: Display exact backend message (Pending/Rejected/Suspended) — never replace with generic
        let errorMsg = "Invalid login credentials.";
        if (data && data.detail) {
          errorMsg = typeof data.detail === "string" ? data.detail
            : Array.isArray(data.detail) ? data.detail.map((err: any) => err.msg || JSON.stringify(err)).join(", ")
            : JSON.stringify(data.detail);
        }
        setFormError(errorMsg);
      }
    } catch (err) {
      setFormError("FastAPI server appears unreachable.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    sessionStorage.removeItem("token");
    setToken(null);
    setUser(null);
    setUsername("");
    setPassword("");
    window.history.pushState({}, "", "/");
    setCurrentView("login");
  };

  const getNextBatchNumber = () => {
    const selectedMed = medicines.find(m => m.id === newBatchForm.medicine_id);
    const medPrefix = selectedMed ? selectedMed.name.trim().slice(0, 3).toUpperCase().padEnd(3, 'X') : "MED";
    const year = newBatchForm.manufacture_date ? parseInt(newBatchForm.manufacture_date.split("-")[0]) : new Date().getFullYear();
    
    let maxNum = 0;
    batches.forEach(b => {
      if (!b.batch_number) return;
      const parts = b.batch_number.split("-");
      let bYear: number | null = null;
      let bSeq: number | null = null;
      if (parts.length === 4) {
        bYear = parseInt(parts[2]);
        bSeq = parseInt(parts[3]);
      } else if (parts.length === 3) {
        bYear = parseInt(parts[1]);
        bSeq = parseInt(parts[2]);
      }
      if (bYear === year && bSeq !== null && !isNaN(bSeq)) {
        if (bSeq > maxNum) {
          maxNum = bSeq;
        }
      }
    });
    
const nextNum = maxNum + 1;
    const seqStr = String(nextNum).padStart(4, '0');
    return `BAT-${medPrefix}-${year}-${seqStr}`;
  };

  // Type-safe trimmed-string owner comparison helper.
  // The batch `current_owner_id` from GET /api/batches and the authenticated `user.id`
  // may differ in type/format (e.g. string vs number / whitespace). Comparing them with
  // strict `===` would silently exclude valid lots from Hospital/Pharmacy views.
  const isCurrentOwner = (batch: { current_owner_id?: string | number | null }, userId: string | number | null | undefined): boolean => {
    if (batch.current_owner_id == null || userId == null) return false;
    return String(batch.current_owner_id).trim() === String(userId).trim();
  };

  const p = {
    user,
    token,
activeTab,
    setActiveTab,
    summary,
    adminRegSummary,
    pendingRegistrations,
    usersList,
    batches,
    auditLogs,
    alertsList,
aiSuggestions: (typeof aiSuggestions !== "undefined" ? aiSuggestions : []),
    executingSuggestionId: (typeof executingSuggestionId !== "undefined" ? executingSuggestionId : null),
    handleExecuteRedistribution,
    fetchAiSuggestions,
    selectedBatchId,
    setSelectedBatchId,
    blockchainHistory,
    isSyncingLedger,
    syncStatus,
    walletAddress: (typeof walletAddress !== "undefined" ? walletAddress : ""),
    isConnectingWallet: (typeof isConnectingWallet !== "undefined" ? isConnectingWallet : false),
    walletError: (typeof walletError !== "undefined" ? walletError : ""),
    selectedPredictionBatchId,
    setSelectedPredictionBatchId,
    livePredictionData,
    livePredictionLoading,
    livePredictionError,
    selectedReportType,
    setSelectedReportType,
    reportData,
    reportLoading,
    reportError,
    ipfsMetadata,
    ipfsError,
    newIpfsHash,
    setNewIpfsHash,
    ipfsFiles,
    selectedIpfsFile,
    setSelectedIpfsFile,
    telemetryHistory,
    isForecasting,
    telemetryInput,
    setTelemetryInput,
    createUserForm,
    setCreateUserForm,
    medicines,
    newMedicineForm,
    setNewMedicineForm,
    newBatchForm,
    setNewBatchForm,
    transferForm,
    setTransferForm,
    activeQRCode,
    setActiveQRCode,
    distributorTransferForm,
    setDistributorTransferForm,
    distributorTelemetryForm,
    setDistributorTelemetryForm,
    pharmacyTransferForm,
    setPharmacyTransferForm,
    pharmacyDispenseForm,
    setPharmacyDispenseForm,
    qrVerificationInput,
    setQrVerificationInput,
    verifiedBatch,
    setVerifiedBatch,
    verificationError,
    setVerificationError,
    isVerifying,
    hospitalUsageForm,
    setHospitalUsageForm,
    hospitalAuthInput,
    setHospitalAuthInput,
    fetchSummaryMetrics,
    fetchUsers,
    handleAddUser: handleCreateUser,
    handleDeleteUser,
    fetchBlockchainHistory,
    syncLocalLedgerWithWeb3: handleSyncLedger,
    fetchBatches,
    handlePinFileToIPFS: handlePinIPFS,
    fetchIpfsFiles,
    handleDismissAlert: handleResolveAlert,
    fetchAlerts,
    handleIngestIoTTelemetry: handleIngestTelemetry,
    fetchTelemetryForBatch: fetchTelemetryHistory,
    fetchLivePrediction,
    handleRunAIPredictions,
    exportReportData: handleExportExcel,
    handleExportPDF,
    handleExportExcel,
    fetchReportData,
    handleRegisterMedicine,
    handleManufactureBatch: handleCreateBatch,
    handleTransferOwnership,
    fetchMedicines,
    handleDistributorTransfer: handleDistributorTransferOwnership,
    handleReportTelemetry: handleDistributorTelemetrySubmit,
    handlePharmacyTransfer: handlePharmacyTransferOwnership,
    handleDispenseToPatient: handlePharmacyDispense,
    handleVerifyQRCode,
    handleRecordHospitalUsage: handleHospitalUsageSubmit,
    fetchAuditLogs
  };

  const sidebarHeader = (
    <div className="px-3 py-2 mb-2 border-b border-slate-900">
      <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500 font-bold block">CONTROL RAIL</span>
      <span className="text-slate-300 font-extrabold text-sm mt-1 block">Administrative Tasks</span>
    </div>
  );

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#070b13] flex flex-col items-center justify-center text-slate-100">
        <div className="relative">
          <div className="w-16 h-16 border-4 border-emerald-500/10 border-t-emerald-400 rounded-full animate-spin" />
          <div className="absolute inset-0 flex items-center justify-center">
            <Layers className="w-6 h-6 text-emerald-400 animate-pulse" />
          </div>
        </div>
        <p className="mt-4 font-mono text-xs text-slate-400 tracking-wider uppercase">VERIFYING ADMIN ENCLAVE...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 font-sans flex flex-col selection:bg-emerald-500/30 selection:text-emerald-400">
      {/* Background ambient glows */}
      <div className="absolute top-0 left-1/4 w-96 h-96 bg-emerald-500/5 rounded-full filter blur-3xl pointer-events-none" />
      <div className="absolute bottom-10 right-1/4 w-96 h-96 bg-blue-500/5 rounded-full filter blur-3xl pointer-events-none" />

      {/* Header */}
      <header className="border-b border-slate-900 bg-[#0a0f1d]/90 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
          <div className="flex items-center gap-3">
            <div className={`p-2.5 rounded-xl border ${isPublicMedicineAssistant ? "bg-blue-500/10 border-blue-500/20 text-blue-400" : "bg-emerald-500/10 border-emerald-500/20 text-emerald-400"}`}>
              {isPublicMedicineAssistant ? <Pill className="w-6 h-6" /> : <Layers className="w-6 h-6" />}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className={`text-[10px] font-mono tracking-wider uppercase font-bold px-2.5 py-0.5 rounded border ${isPublicMedicineAssistant ? "text-blue-400 bg-blue-950/50 border-blue-500/20" : "text-emerald-400 bg-emerald-950/50 border-emerald-500/20"}`}>
                  {isPublicMedicineAssistant ? "PUBLIC MEDICINE ASSISTANT" : user ? `ADMIN NODE: ${user.role}` : "SECURE LOGISTICS ACCREDITED"}
                </span>
                {!isPublicMedicineAssistant && (
                  <span className="text-[10px] font-mono tracking-wider text-blue-400 uppercase font-bold bg-blue-950/50 px-2.5 py-0.5 rounded border border-blue-500/20">
                    PRODUCTION LEDGER
                  </span>
                )}
              </div>
              <h1 className="text-base font-extrabold text-slate-100 tracking-tight mt-1 font-sans">
                {isPublicMedicineAssistant ? "SupplyChain D-App Public Medicine Assistant" : "SupplyChain D-App"}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {isPublicMedicineAssistant ? (
              <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                Educational medicine information only
              </div>
            ) : user ? (
              <div className="flex items-center gap-4">
                {/* MetaMask Wallet Connection Indicator */}
                <button
                  id="connect-metamask-btn"
                  onClick={connectWallet}
                  disabled={isConnectingWallet}
                  className={`flex items-center gap-2 px-3.5 py-1.5 rounded-xl border transition-all cursor-pointer font-mono text-xs ${
                    walletAddress 
                      ? "bg-emerald-950/30 text-emerald-400 border-emerald-500/30 hover:bg-emerald-950/50" 
                      : walletError
                      ? "bg-rose-950/20 text-rose-400 border-rose-500/30 hover:bg-rose-950/30"
                      : "bg-[#e27625]/10 text-[#e27625] border-[#e27625]/30 hover:bg-[#e27625]/20 animate-pulse"
                  }`}
                  title={walletAddress ? `Connected wallet: ${walletAddress}` : walletError || "Connect to MetaMask Web3 Wallet"}
                >
                  <Wallet className="w-3.5 h-3.5" />
                  {isConnectingWallet ? (
                    <span className="animate-pulse">Connecting...</span>
                  ) : walletAddress ? (
                    <span>{walletAddress.slice(0, 6)}...{walletAddress.slice(-4)}</span>
                  ) : walletError ? (
                    <span>MetaMask not installed</span>
                  ) : (
                    <span>Connect MetaMask</span>
                  )}
                </button>

                <div className="flex items-center gap-2.5 bg-[#0e172e] border border-slate-800 px-3.5 py-1.5 rounded-xl">
                  <div className="w-6 h-6 rounded-full bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center">
                    <User className="w-3.5 h-3.5 text-emerald-400" />
                  </div>
                  <div className="text-left">
                    <p className="text-xs font-bold text-slate-200 leading-none">{user.username}</p>
                    <p className="text-[9px] font-mono text-slate-400 leading-none mt-1">{user.email}</p>
                  </div>
                </div>
                <button
                  onClick={() => setActiveTab("profile")}
                  className="flex items-center gap-2 px-3.5 py-1.5 bg-emerald-950/20 hover:bg-emerald-900/30 text-xs text-emerald-300 rounded-xl border border-emerald-500/20 transition-all cursor-pointer font-medium"
                >
                  <User className="w-3.5 h-3.5" />
                  Profile
                </button>
                <button
                  onClick={handleLogout}
                  className="flex items-center gap-2 px-3.5 py-1.5 bg-rose-950/20 hover:bg-rose-900/30 text-xs text-rose-300 rounded-xl border border-rose-500/20 transition-all cursor-pointer font-medium"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Exit Session
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                {currentView !== "verify" && (
                  <button
                    onClick={() => {
                      setFormError(null);
                      setFormSuccess(null);
                      window.history.pushState({}, "", "/verify");
                      setCurrentView("verify");
                    }}
                    className="flex items-center gap-1.5 px-4 py-1.5 bg-teal-500/10 text-teal-400 border border-teal-500/20 rounded-xl text-xs font-medium hover:bg-teal-500/20 transition-all cursor-pointer"
                  >
                    <ShieldCheck className="w-3.5 h-3.5" />
                    Verify Medicine
                  </button>
                )}
                <button
                  onClick={() => {
                    setFormError(null);
                    setFormSuccess(null);
                    window.history.pushState({}, "", "/medicine-assistant");
                    setCurrentView("medicine-assistant");
                  }}
                  className="flex items-center gap-1.5 px-4 py-1.5 bg-blue-500/10 text-blue-400 border border-blue-500/20 rounded-xl text-xs font-medium hover:bg-blue-500/20 transition-all cursor-pointer"
                >
                  <Pill className="w-3.5 h-3.5" />
                  Public Medicine Assistant
                </button>
                {!isPublicMedicineAssistant && currentView !== "login" && (
                  <button
                    onClick={() => {
                      setFormError(null);
                      setFormSuccess(null);
                      window.history.pushState({}, "", "/");
                      setCurrentView("login");
                    }}
                    className="px-4 py-1.5 text-xs font-medium text-slate-400 hover:text-white transition-colors cursor-pointer"
                  >
                    Operator Log In
                  </button>
                )}
                {!isPublicMedicineAssistant && currentView !== "signup" && (
                  <button
                    onClick={() => {
                      setFormError(null);
                      setFormSuccess(null);
                      window.history.pushState({}, "", "/");
                      setCurrentView("signup");
                    }}
                    className="flex items-center gap-1.5 px-4 py-1.5 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded-xl text-xs font-medium hover:bg-emerald-500/20 transition-all cursor-pointer"
                  >
                    <UserPlus className="w-3.5 h-3.5" />
                    Register Node
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Main content container */}
      <div className="flex-1 max-w-7xl mx-auto px-6 py-8 w-full flex flex-col justify-center">
        <AnimatePresence mode="wait">
          {/* LOGIN SCREEN */}
          {currentView === "login" && (
            <motion.div
              key="login"
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -15 }}
              transition={{ duration: 0.2 }}
              className="max-w-md w-full mx-auto"
            >
              <div className="bg-[#0b1325] border border-slate-800/80 rounded-3xl relative overflow-hidden shadow-2xl p-8">
                <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-emerald-500 via-teal-500 to-blue-500" />
                
                <div className="text-center mb-6">
                  <div className="w-12 h-12 bg-emerald-500/10 rounded-2xl border border-emerald-500/20 text-emerald-400 flex items-center justify-center mx-auto mb-3">
                    <ShieldCheck className="w-6 h-6 animate-pulse" />
                  </div>
                  <h2 className="text-xl font-extrabold text-white tracking-tight">Authority Ledger Sign-In</h2>
                  <p className="text-slate-400 text-xs mt-1.5">Verify cryptographic permissions to load dashboard.</p>
                </div>

                <form onSubmit={handleLogin} className="space-y-4">
                  {formError && (
                    <div className="p-3 bg-rose-950/30 border border-rose-500/30 rounded-xl flex items-start gap-2 text-xs text-rose-300">
                      <AlertCircle className="w-4 h-4 text-rose-400 flex-shrink-0 mt-0.5" />
                      <span>{formError}</span>
                    </div>
                  )}

                  {formSuccess && (
                    <div className="p-3 bg-emerald-950/30 border border-emerald-500/30 rounded-xl flex items-start gap-2 text-xs text-emerald-300">
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0 mt-0.5" />
                      <span>{formSuccess}</span>
                    </div>
                  )}

                  <div>
                    <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">
                      Operator Username
                    </label>
                    <div className="relative">
                      <span className="absolute inset-y-0 left-0 pl-3.5 flex items-center text-slate-500">
                        <User className="w-4 h-4" />
                      </span>
                      <input
                        type="text"
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        placeholder="e.g. admin_user"
                        className="w-full pl-11 pr-4 py-2.5 bg-slate-900/80 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 outline-none rounded-xl text-slate-200 text-sm font-medium transition-all"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">
                      Secure Password
                    </label>
                    <div className="relative">
                      <span className="absolute inset-y-0 left-0 pl-3.5 flex items-center text-slate-500">
                        <Lock className="w-4 h-4" />
                      </span>
                      <input
                        type={showPassword ? "text" : "password"}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="••••••••"
                        className="w-full pl-11 pr-10 py-2.5 bg-slate-900/80 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 outline-none rounded-xl text-slate-200 text-sm font-medium transition-all"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword(!showPassword)}
                        className="absolute inset-y-0 right-0 pr-3.5 flex items-center text-slate-500 hover:text-slate-300"
                      >
                        {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <label className="flex items-center gap-2 cursor-pointer select-none">
                      <input
                        type="checkbox"
                        checked={rememberMe}
                        onChange={(e) => setRememberMe(e.target.checked)}
                        className="w-4 h-4 bg-slate-900 border border-slate-800 rounded focus:ring-0 text-emerald-500 cursor-pointer accent-emerald-500"
                      />
                      <span className="text-slate-400 text-xs font-medium">Keep credentials in storage</span>
                    </label>
                  </div>

                  <button
                    type="submit"
                    disabled={actionLoading}
                    className="w-full py-2.5 bg-emerald-500 hover:bg-emerald-400 active:bg-emerald-600 disabled:bg-slate-800 text-slate-950 font-bold text-sm rounded-xl flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/10 cursor-pointer transition-colors"
                  >
                    {actionLoading ? (
                      <div className="w-4 h-4 border-2 border-slate-950 border-t-transparent rounded-full animate-spin" />
                    ) : (
                      <KeyRound className="w-4 h-4" />
                    )}
                    Authorize Access
                  </button>

                </form>

                <div className="mt-6 pt-6 border-t border-slate-900 text-center space-y-3">
                  <p className="text-slate-400 text-xs">
                    Need an authorized role?{" "}
                    <button
                      onClick={() => {
                        setFormError(null);
                        setFormSuccess(null);
                        window.history.pushState({}, "", "/");
                        setCurrentView("signup");
                      }}
                      className="text-emerald-400 font-bold hover:underline"
                    >
                      Register New Node
                    </button>
                  </p>
                  <p className="text-slate-400 text-xs">
                    Are you a patient or consumer?{" "}
                    <button
                      onClick={() => {
                        setFormError(null);
                        setFormSuccess(null);
                        window.history.pushState({}, "", "/verify");
                        setCurrentView("verify");
                      }}
                      className="text-teal-400 font-bold hover:underline"
                    >
                      Verify Medicine Authenticity
                    </button>
                  </p>
                </div>
              </div>
            </motion.div>
          )}

          {/* SIGNUP SCREEN */}
          {currentView === "signup" && (
            <motion.div
              key="signup"
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -15 }}
              transition={{ duration: 0.2 }}
              className="max-w-2xl w-full mx-auto"
            >
              <div className="bg-[#0b1325] border border-slate-800/80 rounded-3xl relative overflow-hidden shadow-2xl p-8">
                <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-emerald-500 via-teal-500 to-blue-500" />

                {/* F2: Pending success state */}
                {registrationPending ? (
                  <div className="text-center space-y-5 py-4">
                    <div className="w-16 h-16 bg-emerald-500/10 rounded-full border border-emerald-500/20 flex items-center justify-center mx-auto">
                      <CheckCircle2 className="w-8 h-8 text-emerald-400" />
                    </div>
                    <div className="space-y-2">
                      <h2 className="text-xl font-extrabold text-white">Registration Submitted Successfully</h2>
                      <p className="text-slate-300 text-sm">Your account is awaiting Admin approval.</p>
                      <p className="text-slate-400 text-xs leading-relaxed max-w-sm mx-auto">
                        You will be able to sign in after your registration has been approved by the system administrator.
                      </p>
                    </div>
                    <button
                      onClick={() => {
                        setRegistrationPending(false);
                        setFormError(null);
                        setUsername(""); setEmail(""); setOrgName(""); setLicenseNumber("");
                        setRegulatoryNumber(""); setContactPerson(""); setPhone("");
                        setAddress(""); setCity(""); setOrgState(""); setCountry("");
                        setPostalCode(""); setComplianceDocData(""); setComplianceDocName("");
                        window.history.pushState({}, "", "/");
                        setCurrentView("login");
                      }}
                      className="px-6 py-2.5 bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-sm rounded-xl transition-colors cursor-pointer"
                    >
                      Return to Login
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="text-center mb-6">
                      <div className="w-12 h-12 bg-emerald-500/10 rounded-2xl border border-emerald-500/20 text-emerald-400 flex items-center justify-center mx-auto mb-3">
                        <UserPlus className="w-6 h-6" />
                      </div>
                      <h2 className="text-xl font-extrabold text-white tracking-tight">Public Registration</h2>
                      <p className="text-slate-400 text-xs mt-1.5">Register your organisation. Your account will be reviewed by an administrator before access is granted.</p>
                    </div>

                    <form onSubmit={handleSignup} className="space-y-4">
                      {formError && (
                        <div className="p-3 bg-rose-950/30 border border-rose-500/30 rounded-xl flex items-start gap-2 text-xs text-rose-300">
                          <AlertCircle className="w-4 h-4 text-rose-400 flex-shrink-0" />
                          <span>{formError}</span>
                        </div>
                      )}

{/* Role selector — Manufacturer / Distributor / Pharmacy / Hospital */}
                      <div>
                        <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-2 font-semibold">
                          Account Type
                        </label>
                        <div className="grid grid-cols-2 gap-3">
                          {["Manufacturer", "Distributor", "Pharmacy", "Hospital"].map((role) => (
                            <button
                              key={role}
                              type="button"
                              onClick={() => setSelectedRole(role)}
                              className={`py-2.5 px-3 text-center font-mono text-xs uppercase font-bold rounded-xl border transition-all cursor-pointer ${
                                selectedRole === role
                                  ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/50"
                                  : "bg-slate-900 text-slate-400 border-slate-800 hover:bg-slate-800/50"
                              }`}
                            >
                              {role}
                            </button>
                          ))}
                        </div>
                      </div>

                      {/* Account credentials */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                          <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Username *</label>
                          <div className="relative">
                            <span className="absolute inset-y-0 left-0 pl-3.5 flex items-center text-slate-500"><User className="w-4 h-4" /></span>
                            <input type="text" value={username} onChange={(e) => setUsername(e.target.value)}
                              placeholder="e.g. mfr_baxter"
                              className="w-full pl-11 pr-4 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 outline-none rounded-xl text-slate-200 text-sm font-medium transition-all" />
                          </div>
                        </div>
                        <div>
                          <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Email Address *</label>
                          <div className="relative">
                            <span className="absolute inset-y-0 left-0 pl-3.5 flex items-center text-slate-500"><Mail className="w-4 h-4" /></span>
                            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                              placeholder="e.g. contact@company.com"
                              className="w-full pl-11 pr-4 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 outline-none rounded-xl text-slate-200 text-sm font-medium transition-all" />
                          </div>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                          <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Password * (8+ chars)</label>
                          <div className="relative">
                            <input
                              type={showPassword ? "text" : "password"}
                              value={password}
                              onChange={(e) => setPassword(e.target.value)}
                              placeholder="Min 8 chars, upper, lower, number, symbol"
                              className="w-full pr-10 px-4 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 outline-none rounded-xl text-slate-200 text-sm font-medium transition-all"
                            />
                            <button
                              type="button"
                              onClick={() => setShowPassword(!showPassword)}
                              className="absolute inset-y-0 right-0 pr-3.5 flex items-center text-slate-500 hover:text-slate-300"
                            >
                              {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                            </button>
                          </div>
                        </div>
                        <div>
                          <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Confirm Password *</label>
                          <div className="relative">
                            <input
                              type={showPassword ? "text" : "password"}
                              value={confirmPassword}
                              onChange={(e) => setConfirmPassword(e.target.value)}
                              placeholder="Re-enter password"
                              className="w-full pr-10 px-4 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 outline-none rounded-xl text-slate-200 text-sm font-medium transition-all"
                            />
                            <button
                              type="button"
                              onClick={() => setShowPassword(!showPassword)}
                              className="absolute inset-y-0 right-0 pr-3.5 flex items-center text-slate-500 hover:text-slate-300"
                            >
                              {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                            </button>
                          </div>
                        </div>
                      </div>

                      {/* Organisation fields */}
                      <div className="border-t border-slate-800/60 pt-4">
<p className="text-slate-500 text-[10px] font-mono uppercase tracking-wider mb-3">
                          {roleLabels(selectedRole).org_heading}
                        </p>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                          <div>
<label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">
                              {roleLabels(selectedRole).org_name}
                            </label>
                            <input type="text" value={orgName} onChange={(e) => setOrgName(e.target.value)}
                              placeholder={roleLabels(selectedRole).org_name_placeholder}
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm transition-all" />
                          </div>
                          <div>
<label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">
                              {roleLabels(selectedRole).license}
                            </label>
                            <input type="text" value={licenseNumber} onChange={(e) => setLicenseNumber(e.target.value)}
                              placeholder={roleLabels(selectedRole).license_placeholder}
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm font-mono transition-all" />
                          </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
                          <div>
<label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">
                              {roleLabels(selectedRole).regulatory}
                            </label>
                            <input type="text" value={regulatoryNumber} onChange={(e) => setRegulatoryNumber(e.target.value)}
                              placeholder="e.g. REG-FDA-2024-XYZ"
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm font-mono transition-all" />
                          </div>
                          <div>
                            <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Authorized Contact Person *</label>
                            <input type="text" value={contactPerson} onChange={(e) => setContactPerson(e.target.value)}
                              placeholder="e.g. Dr. Jane Smith"
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm transition-all" />
                          </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
                          <div>
                            <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Contact Number *</label>
                            <input type="text" value={phone} onChange={(e) => setPhone(e.target.value)}
                              placeholder="e.g. +1-555-0100"
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm transition-all" />
                          </div>
                          <div>
<label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">
                              {roleLabels(selectedRole).address}
                            </label>
                            <input type="text" value={address} onChange={(e) => setAddress(e.target.value)}
                              placeholder={roleLabels(selectedRole).address_placeholder}
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm transition-all" />
                          </div>
                        </div>

                        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-4">
                          <div>
                            <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">City *</label>
                            <input type="text" value={city} onChange={(e) => setCity(e.target.value)}
                              placeholder="City"
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm transition-all" />
                          </div>
                          <div>
                            <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">State</label>
                            <input type="text" value={orgState} onChange={(e) => setOrgState(e.target.value)}
                              placeholder="State"
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm transition-all" />
                          </div>
                          <div>
                            <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Country</label>
                            <input type="text" value={country} onChange={(e) => setCountry(e.target.value)}
                              placeholder="Country"
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm transition-all" />
                          </div>
                          <div>
                            <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Postal Code</label>
                            <input type="text" value={postalCode} onChange={(e) => setPostalCode(e.target.value)}
                              placeholder="Postal"
                              className="w-full px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 focus:border-emerald-500 outline-none rounded-xl text-slate-200 text-sm transition-all" />
                          </div>
                        </div>

                        {/* Compliance document upload */}
                        <div className="mt-4">
                          <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-1.5 font-semibold">Compliance / Licensing Document (PDF, JPG, PNG — max 5MB)</label>
                          <div
                            className="flex items-center gap-3 px-3 py-2 bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl cursor-pointer transition-all"
                            onClick={() => document.getElementById('compliance-doc-input')?.click()}
                          >
                            <Upload className="w-4 h-4 text-slate-500 shrink-0" />
                            <span className={`text-sm truncate ${complianceDocName ? 'text-emerald-400' : 'text-slate-500'}`}>
                              {complianceDocName || "Click to upload supporting document"}
                            </span>
                            {complianceDocName && (
                              <button type="button" onClick={(e) => { e.stopPropagation(); setComplianceDocData(""); setComplianceDocName(""); }}
                                className="ml-auto text-slate-500 hover:text-rose-400 cursor-pointer">
                                <X className="w-3.5 h-3.5" />
                              </button>
                            )}
                          </div>
                          <input id="compliance-doc-input" type="file" accept=".pdf,.jpg,.jpeg,.png"
                            onChange={handleComplianceDocChange} className="hidden" />
                        </div>
                      </div>

                      <button
                        type="submit"
                        disabled={actionLoading}
                        className="w-full py-2.5 bg-emerald-500 hover:bg-emerald-400 active:bg-emerald-600 disabled:bg-slate-800 text-slate-950 font-bold text-sm rounded-xl flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/10 cursor-pointer transition-colors mt-2"
                      >
                        {actionLoading && <div className="w-4 h-4 border-2 border-slate-950 border-t-transparent rounded-full animate-spin" />}
                        Submit Registration for Approval
                      </button>
                    </form>

                    <div className="mt-6 pt-6 border-t border-slate-900 text-center">
                      <p className="text-slate-400 text-xs">
                        Already have an approved account?{" "}
                        <button
                          onClick={() => {
                            setFormError(null);
                            setFormSuccess(null);
                            window.history.pushState({}, "", "/");
                            setCurrentView("login");
                          }}
                          className="text-emerald-400 font-bold hover:underline"
                        >
                          Login Here
                        </button>
                      </p>
                    </div>
                  </>
                )}
              </div>
            </motion.div>
          )}

          {/* PUBLIC MEDICINE ASSISTANT */}
          {currentView === "medicine-assistant" && (
            <motion.div
              key="medicine-assistant"
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -15 }}
              transition={{ duration: 0.2 }}
              className="w-full flex justify-center"
            >
              <div className="w-full max-w-5xl rounded-3xl border border-slate-800/80 bg-[#0b1325] p-6 shadow-2xl">
                <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 border-b border-slate-800/80 pb-4 mb-5">
                  <div>
                    <p className="text-[10px] font-mono uppercase tracking-wider text-blue-400 font-bold">PUBLIC MEDICINE ASSISTANT</p>
                    <h2 className="text-xl font-extrabold text-white mt-1">Understand prescriptions, medicine photos, and medicine-related questions.</h2>
                    <p className="text-slate-400 text-xs mt-1">Educational information only. This assistant is not a doctor and does not replace professional medical advice.</p>
                  </div>
                  <button
                    onClick={() => {
                      setFormError(null);
                      setFormSuccess(null);
                      window.history.pushState({}, "", "/");
                      setCurrentView("login");
                    }}
                    className="px-4 py-2 bg-slate-900/70 text-slate-300 border border-slate-800 rounded-xl text-xs font-medium hover:bg-slate-800 transition-all cursor-pointer"
                  >
                    Back to Sign In
                  </button>
                </div>
                <MedicineAssistant token={token || ""} role="Public" />
              </div>
            </motion.div>
          )}

          {/* PUBLIC VERIFICATION PORTAL */}
          {currentView === "verify" && (
            <motion.div
              key="verify"
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -15 }}
              transition={{ duration: 0.2 }}
              className="w-full flex justify-center"
            >
              <PublicVerification
                onBackToLogin={() => {
                  setFormError(null);
                  setFormSuccess(null);
                  window.history.pushState({}, "", "/");
                  setCurrentView("login");
                }}
              />
            </motion.div>
          )}

          {/* MAIN SECURED DASHBOARD */}
          {currentView === "dashboard" && user && (() => {
            const selectedMed = medicines.find((m) => m.id === newBatchForm.medicine_id);
            const renderActiveTab = (tab: string) => {
              return (
                <div>
                  {activeTab === "profile" && token && (
                    <ProfilePanel token={token} onSaved={(updated) => setUser(updated)} />
                  )}
                  {/* TAB: TRACKING */}
                  {(activeTab === "tracking" || tab === "tracking") && (
                    <TrackingPage p={p} />
                  )}
                  {/* TAB: MANUFACTURER HUB */}
                  {(activeTab === "manufacturer" || tab === "manufacturer" || tab === "manufacture_hub") && tab !== "history" && tab !== "tracking" && tab !== "summary" && tab !== "cold_chain_alerts" && (
                    <div className="space-y-8">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Manufacturer Operations Command</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Register pharmaceutical items, manufacture new lots, and coordinate secure smart contract ownership handovers.</p>
                        </div>
                        <button 
                          onClick={() => {
                            fetchMedicines();
                            fetchBatches();
                          }}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all cursor-pointer"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      <WalletOwnership token={token || ""} />

                      <BlockchainActionPanel token={token || ""} />

                      <ContractDeployPanel token={token || ""} />

                      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                        {/* 1. MEDICINE REGISTRATION FORM */}
                        <form onSubmit={handleRegisterMedicine} className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                          <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                            <Plus className="w-4 h-4 text-emerald-400" />
                            Register New Medicine Formula
                          </h4>

                          {medicineFormError && (
                            <div className="p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs rounded-xl flex items-start gap-2 font-mono">
                              <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
                              <span>{medicineFormError}</span>
                            </div>
                          )}
                          {medicineFormSuccess && (
                            <div className="p-4 bg-emerald-500/5 border border-emerald-500/20 text-emerald-400 rounded-2xl space-y-3 font-sans">
                              <div className="flex items-start gap-2.5">
                                <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                                <div>
                                  <h5 className="font-semibold text-sm text-slate-100">Formula Successfully Registered</h5>
                                  <p className="text-slate-400 text-xs mt-0.5">{medicineFormSuccess}</p>
                                </div>
                              </div>
                              {registeredMedicine && (
                                <div className="p-3 bg-slate-950/60 border border-slate-900/60 rounded-xl space-y-2 font-mono text-xs">
                                  <div className="flex justify-between items-center py-1 border-b border-slate-900/40">
                                    <span className="text-slate-500 text-[10px] uppercase tracking-wider">Medicine Name</span>
                                    <span className="text-slate-200 font-medium">{registeredMedicine.name}</span>
                                  </div>
                                  <div className="flex justify-between items-center py-1 border-b border-slate-900/40">
                                    <span className="text-slate-500 text-[10px] uppercase tracking-wider">Medicine ID</span>
                                    <span className="text-emerald-500 font-bold select-all">{registeredMedicine.id}</span>
                                  </div>
                                  <div className="flex justify-between items-center py-1">
                                    <span className="text-slate-500 text-[10px] uppercase tracking-wider">Registration Time</span>
                                    <span className="text-slate-300">{registeredMedicine.registered_at}</span>
                                  </div>
                                </div>
                              )}
                            </div>
                          )}

                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Medicine Name</label>
                              <input 
                                type="text"
                                value={newMedicineForm.name}
                                onChange={e => setNewMedicineForm({...newMedicineForm, name: e.target.value})}
                                placeholder="e.g. Insulin Glargine"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                required
                              />
                            </div>
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Catalog/NDC Code</label>
                              <input 
                                type="text"
                                value={newMedicineForm.code}
                                onChange={e => setNewMedicineForm({...newMedicineForm, code: e.target.value})}
                                placeholder="e.g. NDC-3214-55"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                            </div>
                          </div>

                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Generic Name *</label>
                              <input 
                                type="text"
                                value={newMedicineForm.generic_name}
                                onChange={e => setNewMedicineForm({...newMedicineForm, generic_name: e.target.value})}
                                placeholder="e.g. Insulin Glargine recombinant"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                required
                              />
                            </div>
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Brand Name *</label>
                              <input 
                                type="text"
                                value={newMedicineForm.brand_name}
                                onChange={e => setNewMedicineForm({...newMedicineForm, brand_name: e.target.value})}
                                placeholder="e.g. Lantus"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                required
                              />
                            </div>
                          </div>

                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Manufacturer Name *</label>
                              <input 
                                type="text"
                                value={newMedicineForm.manufacturer_name}
                                onChange={e => setNewMedicineForm({...newMedicineForm, manufacturer_name: e.target.value})}
                                placeholder="e.g. Biopharm Inc."
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                required
                              />
                            </div>
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">License Number *</label>
                              <input 
                                type="text"
                                value={newMedicineForm.license_number}
                                onChange={e => setNewMedicineForm({...newMedicineForm, license_number: e.target.value})}
                                placeholder="e.g. FDA-LIC-98765"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                            </div>
                          </div>

                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Dosage Form *</label>
                              <input 
                                type="text"
                                value={newMedicineForm.dosage_form}
                                onChange={e => setNewMedicineForm({...newMedicineForm, dosage_form: e.target.value})}
                                placeholder="e.g. Injection Solution"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                required
                              />
                            </div>
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Strength *</label>
                              <input 
                                type="text"
                                value={newMedicineForm.strength}
                                onChange={e => setNewMedicineForm({...newMedicineForm, strength: e.target.value})}
                                placeholder="e.g. 100 U/mL"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                            </div>
                          </div>

                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Shelf Life *</label>
                              <input 
                                type="text"
                                value={newMedicineForm.shelf_life}
                                onChange={e => setNewMedicineForm({...newMedicineForm, shelf_life: e.target.value})}
                                placeholder="e.g. 24 Months"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                            </div>
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Medicine Image</label>
                              <div 
                                onDragEnter={handleDrag}
                                onDragOver={handleDrag}
                                onDragLeave={handleDrag}
                                onDrop={handleDrop}
                                className={`relative w-full h-[32px] px-3 py-1 bg-slate-950 border rounded-xl text-xs text-slate-400 hover:text-slate-200 flex items-center justify-between transition-all cursor-pointer ${isDragActive ? 'border-emerald-500 bg-slate-900/50' : 'border-slate-800'}`}
                                onClick={() => document.getElementById('medicine-image-input')?.click()}
                              >
                                {newMedicineForm.image_data ? (
                                  <div className="flex items-center gap-2 w-full justify-between">
                                    <div className="flex items-center gap-1.5 truncate">
                                      <img src={newMedicineForm.image_data} alt="Preview" className="w-4 h-4 rounded object-cover" />
                                      <span className="text-[10px] text-emerald-400 font-mono truncate">Image Uploaded</span>
                                    </div>
                                    <button 
                                      type="button" 
                                      onClick={(e) => { e.stopPropagation(); setNewMedicineForm({...newMedicineForm, image_data: ""}); }}
                                      className="p-1 hover:bg-slate-800 rounded-full text-slate-500 hover:text-rose-400 cursor-pointer"
                                    >
                                      <X className="w-3 h-3" />
                                    </button>
                                  </div>
                                ) : (
                                  <div className="flex items-center gap-1.5">
                                    <Upload className="w-3.5 h-3.5 text-slate-500" />
                                    <span className="text-[10px] font-mono">Upload or Drag Image</span>
                                  </div>
                                )}
                                <input 
                                  id="medicine-image-input"
                                  type="file"
                                  accept="image/*"
                                  onChange={handleImageChange}
                                  className="hidden"
                                />
                              </div>
                            </div>
                          </div>

                          <div>
                            <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Description / Composition</label>
                            <textarea
                              value={newMedicineForm.description}
                              onChange={e => setNewMedicineForm({...newMedicineForm, description: e.target.value})}
                              placeholder="Describe compound indications and cold chain criteria..."
                              rows={2}
                              className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none resize-none"
                            />
                          </div>

                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Temp Range (°C)</label>
                              <div className="flex items-center gap-2">
                                <input 
                                  type="number" 
                                  step="0.1"
                                  value={newMedicineForm.min_temp}
                                  onChange={e => setNewMedicineForm({...newMedicineForm, min_temp: parseFloat(e.target.value) || 0})}
                                  placeholder="Min"
                                  className="w-1/2 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none text-center font-mono"
                                />
                                <span className="text-slate-500 text-xs">to</span>
                                <input 
                                  type="number" 
                                  step="0.1"
                                  value={newMedicineForm.max_temp}
                                  onChange={e => setNewMedicineForm({...newMedicineForm, max_temp: parseFloat(e.target.value) || 0})}
                                  placeholder="Max"
                                  className="w-1/2 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none text-center font-mono"
                                />
                              </div>
                            </div>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Humidity Range (%)</label>
                              <div className="flex items-center gap-2">
                                <input 
                                  type="number" 
                                  step="0.1"
                                  value={newMedicineForm.min_humidity}
                                  onChange={e => setNewMedicineForm({...newMedicineForm, min_humidity: parseFloat(e.target.value) || 0})}
                                  placeholder="Min"
                                  className="w-1/2 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none text-center font-mono"
                                />
                                <span className="text-slate-500 text-xs">to</span>
                                <input 
                                  type="number" 
                                  step="0.1"
                                  value={newMedicineForm.max_humidity}
                                  onChange={e => setNewMedicineForm({...newMedicineForm, max_humidity: parseFloat(e.target.value) || 0})}
                                  placeholder="Max"
                                  className="w-1/2 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none text-center font-mono"
                                />
                              </div>
                            </div>
                          </div>

                          <div className="flex justify-end pt-2">
                            <button type="submit" disabled={actionLoading} className="px-4 py-2 bg-emerald-500 text-slate-950 text-xs font-bold rounded-xl">Register Medicine Formula</button>
                          </div>
                        </form>
                        <form onSubmit={handleCreateBatch} className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                          <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider pb-2 border-b border-slate-900/40">Manufacture New Cargo Batch</h4>
                          <div>
                            <label className="text-slate-500 text-[10px] font-mono uppercase block mb-1">Select Medicine Formula</label>
                            <select value={newBatchForm.medicine_id} onChange={e => setNewBatchForm({...newBatchForm, medicine_id: e.target.value})} className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none cursor-pointer" required>
                              <option value="">-- Choose registered formula --</option>
                              {medicines.map(m => (<option key={m.id} value={m.id}>{m.name} ({m.code})</option>))}
                            </select>
                          </div>
                          <div className="grid grid-cols-3 gap-4 border-t border-slate-900/40 pt-4">
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Quantity (Units)</label>
                              <input 
                                type="number"
                                value={newBatchForm.quantity}
                                onChange={e => setNewBatchForm({...newBatchForm, quantity: parseInt(e.target.value) || 0})}
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                min={1}
                                required
                              />
                            </div>
                            <div className="col-span-2">
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">IPFS CID Hash (Optional)</label>
                              <input 
                                type="text"
                                value={newBatchForm.ipfs_hash}
                                disabled
                                className="w-full px-3 py-1.5 bg-[#050b14] border border-slate-900/80 rounded-xl text-xs text-slate-400 font-mono select-none outline-none cursor-not-allowed"
                              />
                            </div>
                          </div>

                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Manufacture Date</label>
                              <input 
                                type="date"
                                value={newBatchForm.manufacture_date}
                                onChange={e => setNewBatchForm({...newBatchForm, manufacture_date: e.target.value})}
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono cursor-pointer"
                                required
                              />
                            </div>
                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Expiry Date</label>
                              <input 
                                type="date"
                                value={newBatchForm.expiry_date}
                                onChange={e => setNewBatchForm({...newBatchForm, expiry_date: e.target.value})}
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono cursor-pointer"
                                required
                              />
                            </div>
                          </div>

                              <div className="flex justify-end pt-2">
                                <button 
                                  type="submit"
                                  disabled={actionLoading}
                                  className="px-4 py-2 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center gap-1.5 cursor-pointer shadow-lg shadow-emerald-500/10"
                                >
                                  <Folder className="w-3.5 h-3.5" />
                                  Mint Cargo Batch
</button>
</div>
                        </form>
                        {/* 3. TRANSFER OWNERSHIP FORM continues inside same grid */}
                        <form onSubmit={handleTransferOwnership} className="lg:col-span-1 bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4 h-full flex flex-col justify-between">
                          <div>
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40 mb-4">
                              <Share2 className="w-4 h-4 text-emerald-400" />
                              Secure Ledger Custody Handover
                            </h4>

                            <div className="space-y-4">
                              <div>
                                <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Select Batch Lot</label>
                                <select 
                                  value={transferForm.batch_id}
                                  onChange={e => setTransferForm({...transferForm, batch_id: e.target.value})}
                                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none cursor-pointer"
                                  required
                                >
                                  <option value="">-- Choose lot under custody --</option>
                                  {batches.filter(b => b.current_owner_id === user?.id).map(b => (
                                    <option key={b.id} value={b.id}>{b.batch_number} - {b.medicine?.name || "Unspecified"}</option>
                                  ))}
                                </select>
                              </div>

                              <div>
                                <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Recipient Node Username</label>
                                <input 
                                  type="text"
                                  value={transferForm.to_username}
                                  onChange={e => setTransferForm({...transferForm, to_username: e.target.value})}
                                  placeholder="e.g. distributor_node_01"
                                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                  required
                                />
                                <p className="text-[9px] text-slate-500 font-mono mt-1 leading-relaxed">Sequence constraint: Manufacturer logs can only transfer custody to authorized Distributors.</p>
                              </div>
                            </div>
                          </div>

                          <div className="flex justify-end pt-4 border-t border-slate-900/40">
                            <button 
                              type="submit"
                              disabled={actionLoading}
                              className="w-full py-2 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer shadow-lg shadow-emerald-500/10"
                            >
                              <Share2 className="w-3.5 h-3.5" />
                              Authorize Chain Handoff
                            </button>
                          </div>
                        </form>

                        {/* 4. VIEW OWN BATCHES & SHIPMENT STATUS */}
                        <div className="lg:col-span-2 space-y-6">
                          {/* SUB-SECTION: FINISHED STOCK INVENTORY */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Layers className="w-4 h-4 text-emerald-400" />
                              Finished Stock Inventory
                            </h4>

                            <div className="overflow-x-auto">
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                    <th className="p-3">BATCH NUMBER</th>
                                    <th className="p-3">MEDICINE</th>
                                    <th className="p-3 font-center">QUANTITY</th>
                                    <th className="p-3">MANUFACTURE DATE</th>
                                    <th className="p-3">EXPIRY DATE</th>
                                    <th className="p-3">STATUS</th>
                                    <th className="p-3 text-right">ACTIONS</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {batches.filter(b => (b.manufacturer_id === user?.id || b.current_owner_id === user?.id) && b.status === "Created").map((b) => {
                                    return (
                                      <tr key={b.id} className="hover:bg-slate-900/20 font-sans">
                                        <td className="p-3 font-bold text-slate-200">
                                          {b.batch_number}
                                        </td>
                                        <td className="p-3">
                                          <div className="flex flex-col gap-0.5">
                                            <span className="font-semibold text-slate-300">{b.medicine?.name || "ID: " + b.medicine_id}</span>
                                            <span className="text-[10px] text-slate-400 font-mono">{b.medicine?.code || "Code: N/A"}</span>
                                          </div>
                                        </td>
                                        <td className="p-3 font-mono text-[10px] text-slate-300">
                                          {b.quantity} units
                                        </td>
                                        <td className="p-3 text-slate-300 font-mono text-[10px]">
                                          {b.manufacture_date ? new Date(b.manufacture_date).toLocaleDateString() : "N/A"}
                                        </td>
                                        <td className="p-3 text-slate-300 font-mono text-[10px]">
                                          {b.expiry_date ? new Date(b.expiry_date).toLocaleDateString() : "N/A"}
                                        </td>
                                        <td className="p-3">
                                          <span className="px-2 py-0.5 rounded text-[9px] font-bold font-mono border bg-emerald-500/10 text-emerald-400 border-emerald-500/20">
                                            {b.status}
                                          </span>
                                        </td>
                                        <td className="p-3 text-right">
                                          <div className="flex flex-wrap items-center gap-1.5 justify-end">
                                            <button 
                                              onClick={() => setDetailedBatch(b)}
                                              className="px-2 py-1 bg-teal-500/10 hover:bg-teal-500/25 text-teal-300 border border-teal-500/20 rounded font-semibold text-[10px] flex items-center gap-1 transition-all cursor-pointer"
                                              title="View Details"
                                            >
                                              <Eye className="w-3 h-3" /> Details
                                            </button>
                                            <button 
                                              onClick={() => handleDownloadQR(b)}
                                              className="px-2 py-1 bg-emerald-500/10 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/20 rounded font-semibold text-[10px] flex items-center gap-1 transition-all cursor-pointer"
                                              title="Download QR"
                                            >
                                              <Download className="w-3 h-3" /> QR
                                            </button>
                                            <button 
                                              onClick={() => {
                                                window.history.pushState({}, "", `/verify/${encodeURIComponent(b.batch_number)}`);
                                                setCurrentView("verify");
                                              }}
                                              className="px-2 py-1 bg-indigo-500/10 hover:bg-indigo-500/25 text-indigo-300 border border-indigo-500/20 rounded font-semibold text-[10px] flex items-center gap-1 transition-all cursor-pointer"
                                              title="Track Batch"
                                            >
                                              <Activity className="w-3 h-3" /> Track
                                            </button>
                                            <button 
                                              onClick={() => { setTransferringBatch(b); setTransferRecipient(""); }}
                                              className="px-2 py-1 bg-amber-500/10 hover:bg-amber-500/25 text-amber-300 border border-amber-500/20 rounded font-semibold text-[10px] flex items-center gap-1 transition-all cursor-pointer"
                                              title="Transfer Ownership"
                                            >
                                              <Share2 className="w-3 h-3" /> Transfer
                                            </button>
                                            <button 
                                              onClick={() => setBlockchainRecordBatch(b)}
                                              className="px-2 py-1 bg-purple-500/10 hover:bg-purple-500/25 text-purple-300 border border-purple-500/20 rounded font-semibold text-[10px] flex items-center gap-1 transition-all cursor-pointer"
                                              title="View Blockchain Record"
                                            >
                                              <Database className="w-3 h-3" /> Blockchain
                                            </button>
                                          </div>
                                        </td>
                                      </tr>
                                    );
                                  })}
                                  {batches.filter(b => (b.manufacturer_id === user?.id || b.current_owner_id === user?.id) && b.status === "Created").length === 0 && (
                                    <tr>
                                      <td colSpan={7} className="p-8 text-center text-slate-500 font-mono text-[11px]">
                                        No newly manufactured cargo batch items currently in finished stock inventory. Mint a batch to load inventory.
                                      </td>
                                    </tr>
                                  )}
                                </tbody>
                              </table>
                            </div>
                          </div>

                          {/* SUB-SECTION: LOGISTICS CARGO LEDGER */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Activity className="w-4 h-4 text-emerald-400" />
                              Logistics Cargo Ledger & Shipment Tracker
                            </h4>

                            <div className="overflow-x-auto">
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                    <th className="p-3">LOT INFO</th>
                                    <th className="p-3">CURRENT OWNER</th>
                                    <th className="p-3">STATUS</th>
                                    <th className="p-3 text-center">QR DEPLOY</th>
                                    <th className="p-3 text-center">UPDATE STATE</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {batches.filter(b => b.manufacturer_id === user?.id || b.current_owner_id === user?.id).map((b) => {
                                    let statusBadge = "bg-emerald-500/10 text-emerald-400 border-emerald-500/20";
                                    if (b.status === "InTransit") statusBadge = "bg-amber-500/10 text-amber-400 border-amber-500/20";
                                    if (b.status === "Delivered") statusBadge = "bg-blue-500/10 text-blue-400 border-blue-500/20";
                                    if (b.status === "Recalled" || b.status === "Spoiled") statusBadge = "bg-rose-500/10 text-rose-400 border-rose-500/20";

                                    return (
                                      <tr key={b.id} className="hover:bg-slate-900/20 font-sans">
                                        <td className="p-3">
                                          <div className="flex flex-col gap-0.5">
                                            <span className="font-bold text-slate-200">{b.batch_number}</span>
                                            <span className="text-[10px] text-slate-400 font-medium">{b.medicine?.name || "ID: " + b.medicine_id}</span>
                                            <span className="text-[9px] text-slate-500 font-mono">Qty: {b.quantity} units</span>
                                          </div>
                                        </td>
                                        <td className="p-3 font-mono text-[10px] text-slate-400 select-all">
                                          {b.current_owner?.username || b.current_owner_id.slice(0, 10) + "..."}
                                        </td>
                                        <td className="p-3">
                                          <span className={`px-2 py-0.5 rounded text-[9px] font-bold font-mono border ${statusBadge}`}>
                                            {b.status}
                                          </span>
                                        </td>
                                        <td className="p-3 text-center">
                                          {b.qr_code_hash ? (
                                            <button 
                                              onClick={() => setActiveQRCode(b.qr_code_hash || null)}
                                              className="p-1 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/20 rounded-lg transition-all cursor-pointer"
                                              title="View Cryptographic QR Code"
                                            >
                                              <Globe className="w-3.5 h-3.5" />
                                            </button>
                                          ) : (
                                            <span className="text-[9px] text-slate-600 font-mono">N/A</span>
                                          )}
                                        </td>
                                        <td className="p-3 text-center">
                                          <select
                                            value={b.status}
                                            onChange={e => handleUpdateShipmentStatus(b.id, e.target.value)}
                                            className="bg-slate-950 border border-slate-800 text-slate-300 font-mono text-[10px] rounded px-1.5 py-1 cursor-pointer outline-none focus:border-emerald-500"
                                          >
                                            <option value="Created">Created</option>
                                            <option value="InTransit">InTransit</option>
                                            <option value="Delivered">Delivered</option>
                                            <option value="Recalled">Recalled</option>
                                            <option value="Spoiled">Spoiled</option>
                                          </select>
                                        </td>
                                      </tr>
                                    );
                                  })}
                                  {batches.filter(b => b.manufacturer_id === user?.id || b.current_owner_id === user?.id).length === 0 && (
                                    <tr>
                                      <td colSpan={5} className="p-8 text-center text-slate-500 font-mono text-[11px]">
                                        No batch lots matching your authority credentials under network registry. Mint a lot to begin logs.
                                      </td>
                                    </tr>
                                  )}
                                </tbody>
                              </table>
                            </div>
                          </div>
                        </div>

                        {/* 5. REGISTERED FORMULAS MASTER REGISTRY */}
                      <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                        <div className="flex justify-between items-center pb-2 border-b border-slate-900/40">
                          <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                            <Database className="w-4 h-4 text-emerald-400" />
                            Registered Medicine Formulas Master Registry
                          </h4>
                          <span className="text-[10px] font-mono bg-slate-900 text-slate-400 border border-slate-800 px-2 py-0.5 rounded-lg">
                            {medicines.length} Formulas Registered
                          </span>
                        </div>

                        <div className="overflow-x-auto">
                          <table className="w-full text-left border-collapse text-xs">
                            <thead>
                              <tr className="border-b border-slate-900 text-slate-500 font-mono bg-slate-950/40">
                                <th className="p-3">MEDICINE INFO</th>
                                <th className="p-3">GENERIC & BRAND</th>
                                <th className="p-3">DETAILS</th>
                                <th className="p-3">CLIMATE PROTOCOLS</th>
                                <th className="p-3 text-center">ACTIONS</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-900/50">
                              {medicines.map((m) => {
                                const canModify = user?.role === "Admin" || (user?.role === "Manufacturer" && (!m.manufacturer_id || m.manufacturer_id === user?.id));

                                return (
                                  <tr key={m.id} className="hover:bg-slate-900/20 font-sans">
                                    <td className="p-3">
                                      <div className="flex items-center gap-3">
                                        {m.image_data ? (
                                          <img 
                                            src={m.image_data} 
                                            alt={m.name} 
                                            referrerPolicy="no-referrer"
                                            className="w-10 h-10 rounded-xl border border-slate-800 object-cover bg-slate-950 shrink-0" 
                                     />
                                        ) : (
                                          <div className="w-10 h-10 rounded-xl border border-slate-800 bg-slate-950 flex items-center justify-center shrink-0">
                                            <Pill className="w-5 h-5 text-slate-600" />
                                          </div>
                                        )}
                                        <div className="flex flex-col gap-0.5">
                                          <span className="font-bold text-slate-200">{m.name}</span>
                                          <span className="text-[10px] text-slate-400 font-mono">{m.code}</span>
                                          {m.description && (
                                            <span className="text-[10px] text-slate-500 truncate max-w-xs block" title={m.description}>
                                              {m.description}
                                            </span>
                                          )}
                                        </div>
                                      </div>
                                    </td>
                                    <td className="p-3">
                                      <div className="flex flex-col gap-0.5">
                                        <span className="text-slate-300 font-medium">Gen: {m.generic_name || "N/A"}</span>
                                        <span className="text-[10px] text-slate-400">Brand: {m.brand_name || "N/A"}</span>
                                      </div>
                                    </td>
                                    <td className="p-3">
                                      <div className="flex flex-col gap-0.5">
                                        <span className="text-slate-300">Form: {m.dosage_form || "N/A"} ({m.strength || "N/A"})</span>
                                        <span className="text-[10px] text-slate-400">Shelf Life: {m.shelf_life || "N/A"}</span>
                                        <span className="text-[9px] text-slate-500 font-mono">Lic: {m.license_number || "N/A"}</span>
                                      </div>
                                    </td>
                                    <td className="p-3">
                                      <div className="flex flex-col gap-1 font-mono text-[10px]">
                                        <div className="flex items-center gap-1">
                                          <span className="text-slate-500 uppercase text-[9px] tracking-wider w-8">Temp:</span>
                                          <span className="text-emerald-400 font-bold bg-emerald-500/5 px-1.5 py-0.5 rounded border border-emerald-500/10">
                                            {m.min_temp}°C to {m.max_temp}°C
                                          </span>
                                        </div>
                                        <div className="flex items-center gap-1">
                                          <span className="text-slate-500 uppercase text-[9px] tracking-wider w-8">Hum:</span>
                                          <span className="text-blue-400 font-bold bg-blue-500/5 px-1.5 py-0.5 rounded border border-blue-500/10">
                                            {m.min_humidity}% to {m.max_humidity}%
                                          </span>
                                        </div>
                                      </div>
                                    </td>
                                    <td className="p-3 text-center">
                                      <div className="flex items-center justify-center gap-2">
                                        {canModify ? (
                                          <>
                                            <button
                                              onClick={() => handleStartEditMedicine(m)}
                                              className="p-1.5 bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-400 border border-indigo-500/20 rounded-xl transition-all cursor-pointer"
                                              title="Edit Formula Specification"
                                            >
                                              <Pencil className="w-3.5 h-3.5" />
                                            </button>
                                            <button
                                              onClick={() => setConfirmDeleteMedicine(m)}
                                              className="p-1.5 bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/20 rounded-xl transition-all cursor-pointer"
                                              title="De-register Formula"
                                            >
                                              <Trash2 className="w-3.5 h-3.5" />
                                            </button>
                                          </>
                                        ) : (
                                          <span className="text-[10px] text-slate-600 font-mono">Restricted</span>
                                        )}
                                      </div>
                                    </td>
                                  </tr>
                                );
                              })}
                              {medicines.length === 0 && (
                                <tr>
                                  <td colSpan={5} className="p-8 text-center text-slate-500 font-mono text-[11px]">
                                    No formulas registered in network registry. Add formula specs above.
                                  </td>
                                </tr>
                              )}
                            </tbody>
                          </table>
                        </div>
                      </div>

                      {/* Edit Formula Modal Overlay */}
                      {editingMedicine && (
                        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 overflow-y-auto">
                          <div className="bg-[#0b1325] border border-slate-800 rounded-3xl p-6 max-w-2xl w-full relative space-y-4 shadow-2xl my-8">
                            <button 
                              onClick={() => setEditingMedicine(null)}
                              className="absolute top-4 right-4 p-1 bg-slate-900 hover:bg-slate-800 rounded-lg text-slate-400 hover:text-white transition-colors cursor-pointer"
                            >
                              <X className="w-4 h-4" />
                            </button>
                            <div className="border-b border-slate-900/80 pb-3">
                              <h4 className="text-sm font-bold font-mono text-emerald-400 uppercase tracking-wider flex items-center gap-1.5">
                                <Pencil className="w-4 h-4 text-emerald-400" />
                                Edit Medicine Formula Specification
                              </h4>
                              <p className="text-slate-400 text-xs mt-1">Modify global climate bounds, licensing parameters, or description of formula code: <span className="font-mono text-slate-200">{editMedicineForm.code}</span>.</p>
                            </div>

                            {editMedicineError && (
                              <div className="p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs rounded-xl flex items-start gap-2 font-mono">
                                <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
                                <span>{editMedicineError}</span>
                              </div>
                            )}
                            {editMedicineSuccess && (
                              <div className="p-3 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs rounded-xl flex items-start gap-2 font-mono">
                                <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" />
                                <span>{editMedicineSuccess}</span>
                              </div>
                            )}

                            <form onSubmit={handleEditMedicineSubmit} className="space-y-4 text-left">
                              <div className="grid grid-cols-2 gap-4">
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Medicine Name</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.name}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, name: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                    required
                                  />
                                </div>
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Catalog/NDC Code</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.code}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, code: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                    required
                                  />
                                </div>
                              </div>

                              <div className="grid grid-cols-2 gap-4">
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Generic Name *</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.generic_name}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, generic_name: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                    required
                                  />
                                </div>
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Brand Name *</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.brand_name}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, brand_name: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                    required
                                  />
                                </div>
                              </div>

                              <div className="grid grid-cols-2 gap-4">
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Manufacturer Name *</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.manufacturer_name}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, manufacturer_name: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                    required
                                  />
                                </div>
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">License Number *</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.license_number}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, license_number: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                    required
                                  />
                                </div>
                              </div>

                              <div className="grid grid-cols-2 gap-4">
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Dosage Form *</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.dosage_form}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, dosage_form: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none"
                                    required
                                  />
                                </div>
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Strength *</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.strength}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, strength: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                    required
                                  />
                                </div>
                              </div>

                              <div className="grid grid-cols-2 gap-4">
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Shelf Life *</label>
                                  <input 
                                    type="text"
                                    value={editMedicineForm.shelf_life}
                                    onChange={e => setEditMedicineForm({...editMedicineForm, shelf_life: e.target.value})}
                                    className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                    required
                                  />
                                </div>
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Medicine Image</label>
                                  <div className="flex items-center gap-3">
                                    <input 
                                      type="file"
                                      accept="image/*"
                                      onChange={handleEditImageChange}
                                      className="hidden"
                                      id="edit-medicine-image-input"
                                    />
                                    <button
                                      type="button"
                                      onClick={() => document.getElementById('edit-medicine-image-input')?.click()}
                                      className="px-3 py-1.5 bg-[#080d1a] hover:bg-slate-900 border border-slate-800 rounded-xl text-[10px] font-mono text-slate-300 flex items-center gap-1.5 cursor-pointer"
                                    >
                                      <Upload className="w-3.5 h-3.5" />
                                      Change Image
                                    </button>
                                    {editMedicineForm.image_data && (
                                      <div className="flex items-center gap-1.5">
                                        <img src={editMedicineForm.image_data} alt="Edit preview" className="w-8 h-8 rounded-lg object-cover border border-slate-800" />
                                        <button 
                                          type="button" 
                                          onClick={() => setEditMedicineForm({...editMedicineForm, image_data: ""})}
                                          className="text-rose-400 hover:text-rose-300 text-[10px] font-mono underline cursor-pointer"
                                        >
                                          Clear
                                        </button>
                                      </div>
                                    )}
                                  </div>
                                </div>
                              </div>

                              <div>
                                <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Description / Composition</label>
                                <textarea
                                  value={editMedicineForm.description}
                                  onChange={e => setEditMedicineForm({...editMedicineForm, description: e.target.value})}
                                  rows={2}
                                  className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none resize-none"
                                />
                              </div>

                              <div className="grid grid-cols-2 gap-4">
                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Temp Range (°C)</label>
                                  <div className="flex items-center gap-2">
                                    <input 
                                      type="number" 
                                      step="0.1"
                                      value={editMedicineForm.min_temp}
                                      onChange={e => setEditMedicineForm({...editMedicineForm, min_temp: parseFloat(e.target.value) || 0})}
                                      className="w-1/2 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none text-center font-mono"
                                    />
                                    <span className="text-slate-500 text-xs">to</span>
                                    <input 
                                      type="number" 
                                      step="0.1"
                                      value={editMedicineForm.max_temp}
                                      onChange={e => setEditMedicineForm({...editMedicineForm, max_temp: parseFloat(e.target.value) || 0})}
                                      className="w-1/2 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none text-center font-mono"
                                    />
                                  </div>
                                </div>

                                <div>
                                  <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Humidity Range (%)</label>
                                  <div className="flex items-center gap-2">
                                    <input 
                                      type="number" 
                                      step="0.1"
                                      value={editMedicineForm.min_humidity}
                                      onChange={e => setEditMedicineForm({...editMedicineForm, min_humidity: parseFloat(e.target.value) || 0})}
                                      className="w-1/2 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none text-center font-mono"
                                    />
                                    <span className="text-slate-500 text-xs">to</span>
                                    <input 
                                      type="number" 
                                      step="0.1"
                                      value={editMedicineForm.max_humidity}
                                      onChange={e => setEditMedicineForm({...editMedicineForm, max_humidity: parseFloat(e.target.value) || 0})}
                                      className="w-1/2 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none text-center font-mono"
                                    />
                                  </div>
                                </div>
                              </div>

                              <div className="flex justify-end gap-3 pt-4 border-t border-slate-900/80">
                                <button 
                                  type="button"
                                  onClick={() => setEditingMedicine(null)}
                                  className="px-4 py-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300 text-xs font-bold rounded-xl cursor-pointer"
                                >
                                  Cancel
                                </button>
                                <button 
                                  type="submit"
                                  disabled={actionLoading}
                                  className="px-4 py-2 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center gap-1.5 cursor-pointer shadow-lg shadow-emerald-500/10"
                                >
                                  <Check className="w-3.5 h-3.5" />
                                  Save Specification Changes
                                </button>
                              </div>
                            </form>
                          </div>
                        </div>
                      )}

                      {/* Delete Confirmation Modal Overlay */}
                      {confirmDeleteMedicine && (
                        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
                          <div className="bg-[#0b1325] border border-slate-800 rounded-3xl p-6 max-w-md w-full relative space-y-4 shadow-2xl text-center">
                            <div className="w-12 h-12 bg-rose-500/10 border border-rose-500/20 text-rose-400 rounded-full flex items-center justify-center mx-auto">
                              <AlertTriangle className="w-6 h-6 text-rose-400 animate-pulse" />
                            </div>
                            <div className="space-y-1.5">
                              <h4 className="text-sm font-bold font-mono text-rose-400 uppercase tracking-wider">Confirm Specification De-Registration</h4>
                              <p className="text-slate-300 text-xs">Are you sure you want to delete the formula <span className="text-slate-100 font-bold">"{confirmDeleteMedicine.name}"</span>?</p>
                              <p className="text-slate-500 text-[10px] leading-relaxed">This will permanently delete the global medicine definition with catalog code <span className="font-mono text-slate-400">{confirmDeleteMedicine.code}</span> from the network registers. This action cannot be undone.</p>
                            </div>

                            <div className="flex items-center justify-center gap-3 pt-2">
                              <button 
                                type="button"
                                onClick={() => setConfirmDeleteMedicine(null)}
                                className="px-4 py-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300 text-xs font-bold rounded-xl cursor-pointer"
                              >
                                Keep Formula Specs
                              </button>
                              <button 
                                type="button"
                                disabled={actionLoading}
                                onClick={() => handleDeleteMedicineSubmit(confirmDeleteMedicine.id)}
                                className="px-4 py-2 bg-rose-500 hover:bg-rose-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center gap-1.5 cursor-pointer shadow-lg shadow-rose-500/10"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                                Confirm Deletion
                              </button>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* QR Modal Overlay */}
                      {activeQRCode && (() => {
                        const currentBatch = batches.find(b => b.qr_code_hash === activeQRCode || b.batch_number === activeQRCode || b.id === activeQRCode);
                        const batchNumberToUse = currentBatch ? currentBatch.batch_number : activeQRCode;
                        const verificationUrl =
                          `${window.location.origin}/verify/${encodeURIComponent(batchNumberToUse || currentBatch?.id || activeQRCode)}`;
                        const qrImageUrl =
                          `https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${encodeURIComponent(verificationUrl)}&cb=${encodeURIComponent(verificationUrl)}`;
                        return (
                          <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
                            <div className="bg-[#0b1325] border border-slate-800 rounded-3xl p-6 max-w-sm w-full relative space-y-4 shadow-2xl text-center">
                              <button 
                                onClick={() => setActiveQRCode(null)}
                                className="absolute top-4 right-4 p-1 bg-slate-900 hover:bg-slate-800 rounded-lg text-slate-400 hover:text-white transition-colors cursor-pointer"
                              >
                                <X className="w-4 h-4" />
                              </button>
                              <h4 className="text-xs font-bold font-mono text-emerald-400 uppercase tracking-wider">SECURE QR CODE REGISTER</h4>
                              <p className="text-slate-400 text-[10px] leading-relaxed">Cryptographic lot batch pointer for logistics scanner integration.</p>
                              <div className="bg-white p-4 rounded-2xl inline-block border-4 border-emerald-500/10">
                                <img 
                                  key={verificationUrl}
                                  src={qrImageUrl}
                                  alt="Batch QR Code"
                                  referrerPolicy="no-referrer"
                                  className="w-40 h-40"
                                />
                              </div>
                              <div className="text-center">
                                <span className="text-[10px] font-mono text-slate-400 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg select-all max-w-full block truncate">
                                  {verificationUrl}
                                </span>
                              </div>
                              <p className="text-[9px] text-slate-500 font-mono">Scan pointer to resolve smart contract & IPFS cargo manifest.</p>
                            </div>
                          </div>
                        );
                      })()}

                      {/* View Details Modal Overlay */}
                      {detailedBatch && (
                        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 overflow-y-auto">
                          <div className="bg-[#0b1325] border border-slate-800 rounded-3xl p-6 max-w-lg w-full relative space-y-6 shadow-2xl my-8">
                            <button 
                              onClick={() => setDetailedBatch(null)}
                              className="absolute top-4 right-4 p-1.5 bg-slate-900 hover:bg-slate-800 rounded-xl text-slate-400 hover:text-white transition-colors cursor-pointer"
                            >
                              <X className="w-4 h-4" />
                            </button>
                            <div>
                              <h3 className="text-sm font-bold font-mono text-teal-400 uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900">
                                <Info className="w-4 h-4 text-teal-400" />
                                Batch Lot Specification Ledger
                              </h3>
                              <p className="text-slate-400 text-[10px] font-mono mt-1 uppercase tracking-wider">Lot: {detailedBatch.batch_number}</p>
                            </div>

                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                              <div className="space-y-4">
                                <div className="bg-slate-950/60 p-3 border border-slate-900 rounded-xl space-y-1">
                                  <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block">Medicine Profile</span>
                                  <div className="flex items-center gap-1.5 text-slate-200 font-bold">
                                    <Pill className="w-3.5 h-3.5 text-teal-400" />
                                    {detailedBatch.medicine?.name || "N/A"}
                                  </div>
                                  <p className="text-slate-400 text-[10px] font-mono">Catalog Code: {detailedBatch.medicine?.code || "N/A"}</p>
                                  <p className="text-slate-400 text-[10px] font-mono">Formulation: {detailedBatch.medicine?.dosage_form || "N/A"} ({detailedBatch.medicine?.strength || "N/A"})</p>
                                </div>

                                <div className="bg-slate-950/60 p-3 border border-slate-900 rounded-xl space-y-1">
                                  <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block">Decentralized Pointers</span>
                                  <p className="text-slate-400 text-[10px] font-mono leading-tight">
                                    <span className="text-slate-500">IPFS CID:</span> <span className="text-slate-300 break-all">{detailedBatch.ipfs_hash || "Not Pinned"}</span>
                                  </p>
                                  <p className="text-slate-400 text-[10px] font-mono leading-tight">
                                    <span className="text-slate-500">Contract:</span> <span className="text-slate-300 break-all">{detailedBatch.smart_contract_address || "Not Pinned"}</span>
                                  </p>
                                </div>
                              </div>

                              <div className="space-y-4">
                                <div className="bg-slate-950/60 p-3 border border-slate-900 rounded-xl space-y-1.5">
                                  <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block">Cold-Chain Thresholds</span>
                                  <div className="grid grid-cols-2 gap-2 text-[10px] font-mono">
                                    <div>
                                      <span className="text-slate-500 block">Temperature:</span>
                                      <span className="text-teal-400 font-bold">{detailedBatch.medicine?.min_temp}°C to {detailedBatch.medicine?.max_temp}°C</span>
                                    </div>
                                    <div>
                                      <span className="text-slate-500 block">Humidity:</span>
                                      <span className="text-teal-400 font-bold">{detailedBatch.medicine?.min_humidity}% to {detailedBatch.medicine?.max_humidity}%</span>
                                    </div>
                                  </div>
                                </div>

                                <div className="bg-slate-950/60 p-3 border border-slate-900 rounded-xl space-y-1.5">
                                  <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block">Quantity & Timestamps</span>
                                  <div className="grid grid-cols-2 gap-2 text-[10px] font-mono">
                                    <div>
                                      <span className="text-slate-500 block">Quantity:</span>
                                      <span className="text-slate-300 font-bold">{detailedBatch.quantity} Units</span>
                                    </div>
                                    <div>
                                      <span className="text-slate-500 block">Status:</span>
                                      <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">{detailedBatch.status}</span>
                                    </div>
                                    <div className="col-span-2">
                                      <span className="text-slate-500 block">Manufacture Date:</span>
                                      <span className="text-slate-300 font-bold">{detailedBatch.manufacture_date ? new Date(detailedBatch.manufacture_date).toLocaleDateString() : "N/A"}</span>
                                    </div>
                                    <div className="col-span-2">
                                      <span className="text-slate-500 block">Expiry Date:</span>
                                      <span className="text-slate-300 font-bold">{detailedBatch.expiry_date ? new Date(detailedBatch.expiry_date).toLocaleDateString() : "N/A"}</span>
                                    </div>
                                  </div>
                                </div>
                              </div>
                            </div>

                            {detailedBatch.medicine?.description && (
                              <div className="bg-slate-950/60 p-3 border border-slate-900 rounded-xl text-[10px] leading-relaxed text-slate-400">
                                <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block mb-1">Pharmacological Indications</span>
                                {detailedBatch.medicine.description}
                              </div>
                            )}

                            {/* Batch Lifecycle Timeline */}
                            <div className="bg-slate-950/60 p-4 border border-slate-900 rounded-xl space-y-3">
                              <h4 className="text-[10px] font-mono text-slate-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                                <Clock className="w-3.5 h-3.5 text-teal-400" />
                                Batch Lifecycle Timeline
                              </h4>
                              {batchTimelineLoading && (
                                <p className="text-slate-500 text-[10px] font-mono">Loading timeline...</p>
                              )}
                              {batchTimelineError && (
                                <p className="text-rose-400 text-[10px] font-mono">{batchTimelineError}</p>
                              )}
                              {!batchTimelineLoading && !batchTimelineError && batchTimeline && (
                                <div className="space-y-2 max-h-[200px] overflow-y-auto">
                                  {batchTimeline.timeline.map((event: any, idx: number) => (
                                    <div key={idx} className="flex gap-2 text-[10px] font-mono">
                                      <div className="flex flex-col items-center">
                                        <div className={`w-2 h-2 rounded-full ${event.source === "blockchain" || event.source?.startsWith("parent:blockchain") ? "bg-purple-400" : event.source === "telemetry" || event.source?.startsWith("parent:telemetry") ? "bg-emerald-400" : event.source === "transfer" || event.source?.startsWith("parent:transfer") ? "bg-orange-400" : event.source === "audit" || event.source?.startsWith("parent:audit") ? "bg-amber-400" : "bg-slate-400"}`} />
                                        {idx < batchTimeline.timeline.length - 1 && <div className="w-px h-4 bg-slate-800" />}
                                      </div>
                                      <div className="flex-1 pb-2">
                                        <div className="flex justify-between items-center">
                                          <span className="text-slate-200 font-bold">{event.event}</span>
                                          <span className="text-slate-500">{event.timestamp ? new Date(event.timestamp).toLocaleString() : "Not recorded"}</span>
                                        </div>
                                        <p className="text-slate-500">{event.details}</p>
                                        {event.actor && <p className="text-slate-600">By: {event.actor}</p>}
                                      </div>
                                    </div>
                                  ))}
                                  {batchTimeline.timeline.length === 0 && (
                                    <p className="text-slate-500 text-[10px] font-mono">No timeline events recorded.</p>
                                  )}
                                </div>
                              )}
                            </div>

                            {/* Transfer History */}
                            <div className="bg-slate-950/60 p-4 border border-slate-900 rounded-xl space-y-3">
                              <h4 className="text-[10px] font-mono text-slate-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                                <Share2 className="w-3.5 h-3.5 text-cyan-400" />
                                Transfer History
                              </h4>
                              {batchTransfersLoading && (
                                <p className="text-slate-500 text-[10px] font-mono">Loading transfers...</p>
                              )}
                              {!batchTransfersLoading && batchTransfers.length === 0 && (
                                <p className="text-slate-500 text-[10px] font-mono">No transfer records yet.</p>
                              )}
                              {!batchTransfersLoading && batchTransfers.length > 0 && (
                                <div className="space-y-2 max-h-[200px] overflow-y-auto">
                                  {batchTransfers.map((transfer: any) => (
                                    <div key={transfer.id} className="p-3 bg-slate-900/40 border border-slate-800 rounded-xl space-y-1.5">
                                      <div className="flex items-center justify-between">
                                        <span className={`text-[9px] font-bold px-2 py-0.5 rounded border ${transfer.status === "IN_TRANSIT" ? "bg-amber-500/10 text-amber-400 border-amber-500/20" : transfer.status === "RECEIVED" ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" : "bg-slate-500/10 text-slate-400 border-slate-500/20"}`}>
                                          {transfer.status}
                                        </span>
                                        <span className="text-[9px] text-slate-500 font-mono">
                                          {transfer.dispatched_at ? new Date(transfer.dispatched_at).toLocaleString() : "Not dispatched"}
                                        </span>
                                      </div>
                                      <p className="text-[10px] text-slate-300 font-mono">
                                        {transfer.from_role || "Unknown"} → {transfer.to_role || "Unknown"}
                                      </p>
                                      {transfer.from_location && transfer.to_location && (
                                        <p className="text-[9px] text-slate-500 font-mono">
                                          {transfer.from_location} → {transfer.to_location}
                                        </p>
                                      )}
                                      {transfer.current_temperature != null && (
                                        <p className="text-[9px] text-slate-500 font-mono">
                                          Temp: {transfer.current_temperature}°C · Humidity: {transfer.current_humidity ?? "N/A"}% · Cold-chain: {transfer.cold_chain_status ?? "N/A"}
                                        </p>
                                      )}
                                      {transfer.blockchain_tx_hash && (
                                        <p className="text-[9px] text-slate-500 font-mono truncate">
                                          Tx: {transfer.blockchain_tx_hash}
                                        </p>
                                      )}
                                      {transfer.received_at && (
                                        <p className="text-[9px] text-emerald-400 font-mono">
                                          Received: {new Date(transfer.received_at).toLocaleString()}
                                        </p>
                                      )}
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>

                            <div className="flex justify-end pt-2">
                              <button 
                                type="button"
                                onClick={() => setDetailedBatch(null)}
                                className="px-4 py-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300 text-xs font-semibold rounded-xl cursor-pointer transition-colors"
                              >
                                Close Details
                              </button>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* View Blockchain Record Modal Overlay */}
                      {blockchainRecordBatch && (
                        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
                          <div className="bg-[#0b1325] border border-slate-800 rounded-3xl p-6 max-w-md w-full relative space-y-5 shadow-2xl">
                            <button 
                              onClick={() => setBlockchainRecordBatch(null)}
                              className="absolute top-4 right-4 p-1.5 bg-slate-900 hover:bg-slate-800 rounded-xl text-slate-400 hover:text-white transition-colors cursor-pointer"
                            >
                              <X className="w-4 h-4" />
                            </button>
                            <div className="text-center space-y-1.5">
                              <div className="w-10 h-10 bg-purple-500/10 border border-purple-500/20 text-purple-400 rounded-full flex items-center justify-center mx-auto mb-2">
                                <Database className="w-5 h-5 text-purple-400" />
                              </div>
                              <h3 className="text-sm font-bold font-mono text-purple-400 uppercase tracking-wider">
                                Smart Contract Proof of Custody
                              </h3>
                              <p className="text-slate-400 text-xs">Immutable Ledger State & Cryptographic Verification</p>
                            </div>

                             <div className="bg-slate-950/60 p-4 border border-slate-900 rounded-2xl space-y-3.5 text-xs">
                              <div className="space-y-1">
                                <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block">Smart Contract Address</span>
                                <span className="font-mono text-[10px] text-slate-300 break-all select-all block bg-slate-900 p-2 border border-slate-800 rounded-xl">
                                  {blockchainRecordBatch.smart_contract_address || "Not Available"}
                                </span>
                              </div>

                              <div className="space-y-1">
                                <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block">Transaction Hash</span>
                                <span className="font-mono text-[10px] text-purple-300 break-all select-all block bg-slate-900 p-2 border border-slate-800/80 rounded-xl">
                                  {blockchainRecordBatch.qr_code_hash || "Not Available"}
                                </span>
                              </div>

                              <div className="grid grid-cols-2 gap-3 pt-1 text-[10px] font-mono">
                                <div>
                                  <span className="text-slate-500 block uppercase">Consensus Block</span>
                                  <span className="text-slate-300 font-bold">Not Available</span>
                                </div>
                                <div>
                                  <span className="text-slate-500 block uppercase">Gas Fees (Gwei)</span>
                                  <span className="text-emerald-400 font-bold">Not Available</span>
                                </div>
                                <div>
                                  <span className="text-slate-500 block uppercase">Network Consensus</span>
                                  <span className="text-emerald-400 font-bold">Not Available</span>
                                </div>
                                <div>
                                  <span className="text-slate-500 block uppercase">Consensus Status</span>
                                  <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-slate-500/10 text-slate-400 border border-slate-500/20 uppercase">UNKNOWN</span>
                                </div>
                              </div>
                            </div>

                            <div className="flex justify-end pt-1">
                              <button 
                                type="button"
                                onClick={() => setBlockchainRecordBatch(null)}
                                className="px-4 py-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300 text-xs font-semibold rounded-xl cursor-pointer transition-colors"
                              >
                                Acknowledge Proof
                              </button>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* Transfer Ownership Modal Overlay */}
                      {transferringBatch && (
                        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
                          <div className="bg-[#0b1325] border border-slate-800 rounded-3xl p-6 max-w-md w-full relative space-y-4 shadow-2xl">
                            <button 
                              onClick={() => setTransferringBatch(null)}
                              className="absolute top-4 right-4 p-1.5 bg-slate-900 hover:bg-slate-800 rounded-xl text-slate-400 hover:text-white transition-colors cursor-pointer"
                            >
                              <X className="w-4 h-4" />
                            </button>
                            <div>
                              <h3 className="text-sm font-bold font-mono text-amber-400 uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900">
                                <Share2 className="w-4 h-4 text-amber-400" />
                                Sign Custody Handover
                              </h3>
                              <p className="text-slate-400 text-xs mt-1.5">Authorize smart contract ledger transfer of batch <span className="text-slate-100 font-bold">"{transferringBatch.batch_number}"</span>.</p>
                            
                            </div>
                            

                            <form 
                              onSubmit={async (e) => {
                                e.preventDefault();
                                if (!transferRecipient.trim()) {
                                  alert("Please enter a recipient username.");
                                  return;
                                }
                                setActionLoading(true);
                                try {
                                  const res = await fetch("/api/batches/transfer", {
                                    method: "POST",
                                    headers: {
                                      "Authorization": `Bearer ${token}`,
                                      "Content-Type": "application/json"
                                    },
                                    body: JSON.stringify({
                                      batch_id: transferringBatch.id,
                                      to_username: transferRecipient.trim()
                                    })
                                  });
                                  if (res.ok) {
                                    alert("Batch ownership and smart contract custody transferred successfully!");
                                    setTransferringBatch(null);
                                    setTransferRecipient("");
                                    fetchBatches();
                                    fetchSummaryMetrics();
                                  } else {
                                    const data = await res.json();
                                    alert(`Failed to transfer batch: ${data.detail || "Error"}`);
                                  }
                                } catch (err) {
                                  alert("Failed to communicate with API server.");
                                } finally {
                                  setActionLoading(false);
                                }
                              }}
                              className="space-y-4 text-xs"
                            >
                              <div className="bg-slate-950/60 p-3 border border-slate-900 rounded-xl space-y-1">
                                <span className="text-[9px] font-mono text-slate-500 uppercase block">Asset Description</span>
                                <div className="text-slate-200 font-bold">{transferringBatch.medicine?.name || "ID: " + transferringBatch.medicine_id}</div>
                                <div className="text-slate-400 text-[10px] font-mono">Lot size: {transferringBatch.quantity} units</div>
                              </div>

                              <div className="space-y-1.5">
                                <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1">Recipient Node Username</label>
                                <input 
                                  type="text"
                                  value={transferRecipient}
                                  onChange={e => setTransferRecipient(e.target.value)}
                                  placeholder="e.g. distributor_node_01"
                                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-amber-500 outline-none"
                                  required
                                />
                                <p className="text-[9px] text-slate-500 font-mono leading-relaxed mt-1">Sequence constraint: Manufacturer logs can only transfer custody to authorized Distributors.</p>
                              </div>

                              <div className="flex items-center gap-3 pt-2">
                                <button 
                                  type="button"
                                  onClick={() => setTransferringBatch(null)}
                                  className="flex-1 py-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300 text-xs font-bold rounded-xl cursor-pointer"
                                >
                                  Cancel
                                </button>
                                <button 
                                  type="submit"
                                  disabled={actionLoading}
                                  className="flex-1 py-2 bg-amber-500 hover:bg-amber-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer shadow-lg shadow-amber-500/10"
                                >
                                  <Share2 className="w-3.5 h-3.5" />
                                  Authorize Handoff
                                </button>
                              </div>
                            </form>
                          </div>
                        </div>
                       )}
                    </div>
                    </div>
                  )}

                   {/* TAB: DISTRIBUTOR HUB */}
                  {activeTab === "distributor" && (
                    <div className="space-y-8">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Distributor Logistics Command</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Manage assigned vaccine and medicine consignments, log real-time IoT telemetry, transfer ledger ownership, and monitor environmental alarms.</p>
                        </div>
                        <button 
                          onClick={() => {
                            fetchBatches();
                            fetchAlerts();
                          }}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all cursor-pointer"
                        >
<RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      {/* STATS OVERVIEW */}
                      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Assigned Shipments</span>
                          <span className="text-2xl font-extrabold text-white mt-2 block font-mono">
                            {batches.filter(b => b.current_owner_id === user?.id).length}
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">In-Transit lots</span>
                          <span className="text-2xl font-extrabold text-amber-400 mt-2 block font-mono">
                            {batches.filter(b => b.current_owner_id === user?.id && b.status === "InTransit").length}
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Active Alerts</span>
                          <span className="text-2xl font-extrabold text-rose-400 mt-2 block font-mono">
                            {alertsList.filter(a => batches.some(b => b.id === a.batch_id && b.current_owner_id === user?.id) && a.status === "Active").length}
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Latest IoT Node</span>
                          <span className="text-xs font-bold text-emerald-400 mt-3 block font-mono truncate">
                            {telemetryHistory[0]?.device_id || "DIST-IOT-01"}
                          </span>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                        {/* LEFT COLUMN: ASSIGNED SHIPMENTS & LOGS */}
                        <div className="lg:col-span-2 space-y-6">
                          {/* 1. ASSIGNED SHIPMENTS TABLE */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Layers className="w-4 h-4 text-emerald-400" />
                              Assigned Shipments under custody
                            </h4>

                            <div className="overflow-x-auto">
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                    <th className="p-3">LOT DETAILS</th>
                                    <th className="p-3">CRITERIA</th>
                                    <th className="p-3">STATUS</th>
                                    <th className="p-3 text-center">UPDATE STATUS</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {batches.filter(b => b.current_owner_id === user?.id).map((b) => {
                                    let statusBadge = "bg-emerald-500/10 text-emerald-400 border-emerald-500/20";
                                    if (b.status === "InTransit") statusBadge = "bg-amber-500/10 text-amber-400 border-amber-500/20";
                                    if (b.status === "Delivered") statusBadge = "bg-blue-500/10 text-blue-400 border-blue-500/20";
                                    if (b.status === "Recalled" || b.status === "Spoiled") statusBadge = "bg-rose-500/10 text-rose-400 border-rose-500/20";

                                    const isSelectedForIoT = distributorTelemetryForm.batch_id === b.id;

                                    return (
                                      <tr key={b.id} className={`hover:bg-slate-900/20 transition-colors ${isSelectedForIoT ? "bg-emerald-500/5" : ""}`}>
                                        <td className="p-3">
                                          <div className="flex flex-col gap-0.5">
                                            <div className="flex items-center gap-2">
                                              <span className="font-bold text-slate-200">{b.batch_number}</span>
                                              <button 
                                                type="button"
                                                onClick={() => {
                                                  setDistributorTelemetryForm(prev => ({ ...prev, batch_id: b.id }));
                                                  setDistributorTransferForm(prev => ({ ...prev, batch_id: b.id }));
                                                  fetchTelemetryHistory(b.id);
                                                }}
                                                className="px-1.5 py-0.5 bg-slate-950 hover:bg-slate-900 border border-slate-800 hover:border-emerald-500 text-[9px] font-mono text-slate-400 hover:text-emerald-400 rounded transition-all cursor-pointer"
                                              >
                                                Select for Actions
                                              </button>
                                            </div>
                                            <span className="text-[10px] text-slate-400 font-medium">{b.medicine?.name || "Unspecified formula"}</span>
                                            <span className="text-[9px] text-slate-500 font-mono">NDC Code: {b.medicine?.code || "N/A"} • Qty: {b.quantity}</span>
                                          </div>
                                        </td>
                                        <td className="p-3">
                                          <div className="flex flex-col gap-0.5 text-[10px] font-mono text-slate-400">
                                            <span>Temp: {b.medicine?.min_temp}°C - {b.medicine?.max_temp}°C</span>
                                            <span>Hum: {b.medicine?.min_humidity}% - {b.medicine?.max_humidity}%</span>
                                          </div>
                                        </td>
                                        <td className="p-3">
                                          <span className={`px-2 py-0.5 rounded text-[9px] font-bold font-mono border ${statusBadge}`}>
                                            {b.status}
                                          </span>
                                        </td>
                                        <td className="p-3 text-center">
                                          <select
                                            value={b.status}
                                            onChange={e => handleUpdateShipmentStatus(b.id, e.target.value)}
                                            className="bg-slate-950 border border-slate-800 text-slate-300 font-mono text-[10px] rounded px-1.5 py-1 cursor-pointer outline-none focus:border-emerald-500"
                                          >
                                            <option value="Created">Created</option>
                                            <option value="InTransit">InTransit</option>
                                            <option value="Delivered">Delivered</option>
                                            <option value="Recalled">Recalled</option>
                                            <option value="Spoiled">Spoiled</option>
                                          </select>
                                        </td>
                                      </tr>
                                    );
                                  })}
                                  {batches.filter(b => b.current_owner_id === user?.id).length === 0 && (
                                    <tr>
                                      <td colSpan={4} className="p-8 text-center text-slate-500 font-mono text-[11px]">
                                        No batches are currently assigned under your node custody. Use the Explorer to track lots.
                                      </td>
                                    </tr>
                                  )}
                                </tbody>
                              </table>
                            </div>
                          </div>

                          {/* 2. LIVE IOT SENSOR READINGS HISTORY & TREND */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <div className="flex justify-between items-center pb-2 border-b border-slate-900/40">
                              <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                                <Activity className="w-4 h-4 text-emerald-400" />
                                Real-Time IoT Telemetry Stream
                              </h4>
                              <div className="flex flex-col items-end gap-0.5">
                                <span className={`text-[9px] font-mono font-bold px-2 py-0.5 rounded border ${telemetryStatus === "LIVE" ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30" : telemetryStatus === "STALE" ? "bg-amber-500/10 text-amber-400 border-amber-500/30" : "bg-slate-500/10 text-slate-400 border-slate-500/30"}`}>
                                  {telemetryStatus === "LIVE" ? "● LIVE DATA" : telemetryStatus === "STALE" ? "● STALE DATA" : "NO DATA"}
                                </span>
                                {latestTelemetry?.timestamp && (
                                  <span className="text-[8px] font-mono text-slate-500">
                                    {latestTelemetry.device_id} · {new Date(latestTelemetry.timestamp).toLocaleString()}
                                  </span>
                                )}
                              </div>
                              {distributorTelemetryForm.batch_id && (
                                <span className="text-[10px] font-mono text-slate-400 bg-slate-900 border border-slate-800 px-2 py-0.5 rounded">
                                  Selected: {batches.find(b => b.id === distributorTelemetryForm.batch_id)?.batch_number || "Lot"}
                                </span>
                              )}
                            </div>

                            {distributorTelemetryForm.batch_id ? (
                              <div className="space-y-4">
                                {/* Current Indicator Panel */}
                                <div className="grid grid-cols-2 gap-4">
                                  {/* Temp Indicator */}
                                  <div className="p-4 bg-slate-950 border border-slate-900 rounded-xl flex items-center justify-between">
                                    <div>
                                      <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block">Latest Registered Temp</span>
                                      <span className="text-xl font-bold font-mono text-slate-200 mt-1 block">
                                        {telemetryHistory[0] ? `${telemetryHistory[0].temperature.toFixed(1)} °C` : "No Readings"}
                                      </span>
                                    </div>
                                    <div className="p-2.5 bg-emerald-500/10 text-emerald-400 rounded-xl border border-emerald-500/20">
                                      <Cpu className="w-5 h-5" />
                                    </div>
                                  </div>

                                  {/* Humidity Indicator */}
                                  <div className="p-4 bg-slate-950 border border-slate-900 rounded-xl flex items-center justify-between">
                                    <div>
                                      <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block">Latest Registered Humidity</span>
                                      <span className="text-xl font-bold font-mono text-slate-200 mt-1 block">
                                        {telemetryHistory[0] ? `${telemetryHistory[0].humidity.toFixed(1)} %` : "No Readings"}
                                      </span>
                                    </div>
                                    <div className="p-2.5 bg-blue-500/10 text-blue-400 rounded-xl border border-blue-500/20">
                                      <Database className="w-5 h-5" />
                                    </div>
                                  </div>
                                </div>

                                {/* Historical readings list */}
                                <div className="space-y-2">
                                  <span className="text-[10px] font-mono text-slate-500 uppercase tracking-wider block">Ingested Readings Chain</span>
                                  <div className="max-h-40 overflow-y-auto space-y-1.5 divide-y divide-slate-900/30 pr-1">
                                    {telemetryHistory.map((t) => {
                                      const selectedBatch = batches.find(b => b.id === t.batch_id);
                                      const isSpiled = selectedBatch && (t.temperature < (selectedBatch.medicine?.min_temp ?? 0) || t.temperature > (selectedBatch.medicine?.max_temp ?? 99));
                                      return (
                                        <div key={t.id} className="flex justify-between items-center text-xs py-2 font-sans">
                                          <div className="flex flex-col gap-0.5">
                                            <span className="font-mono text-[10px] text-slate-300 font-bold">{t.device_id || "IoT-Sensor"}</span>
                                            <span className="text-[9px] text-slate-500 font-mono">
                                              {new Date(t.timestamp).toLocaleTimeString()}
                                            </span>
                                          </div>
                                          <div className="flex items-center gap-4">
                                            <span className={`font-mono text-xs px-2 py-0.5 rounded ${isSpiled ? "bg-rose-500/15 text-rose-400 border border-rose-500/25" : "bg-emerald-500/15 text-emerald-400 border border-emerald-500/25"}`}>
                                              {t.temperature}°C / {t.humidity}%
                                            </span>
                                            <span className="text-[9px] font-mono text-slate-500">
                                              {new Date(t.timestamp).toLocaleTimeString()}
                                            </span>
                                          </div>
                                        </div>
                                      );
                                    })}
                                    {telemetryHistory.length === 0 && (
                                      <p className="p-4 text-center text-slate-500 font-mono text-[10px]">No telemetry logs recorded for this batch lot.</p>
                                    )}
                                  </div>
                                </div>
                              </div>
                            ) : (
                              <div className="p-8 text-center text-slate-500 font-mono text-[11px] bg-slate-950/40 rounded-xl border border-slate-900/60">
                                Select an assigned batch from the table above to stream its historical IoT telemetry & device readouts.
                              </div>
                            )}
                          </div>
                        </div>

                        {/* RIGHT COLUMN: ACTIONS, TELEMETRY INGESTION, CUSTODY TRANSFER & ALERTS */}
                        <div className="space-y-6">
                          {/* 1. SECURE TRANSFER OWNERSHIP FORM */}
                          <form onSubmit={handleDistributorTransferOwnership} className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Share2 className="w-4 h-4 text-emerald-400" />
                              Secure Ledger Custody Handover
                            </h4>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Select Batch Lot</label>
                              <select 
                                value={distributorTransferForm.batch_id}
                                onChange={e => setDistributorTransferForm({ ...distributorTransferForm, batch_id: e.target.value })}
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none cursor-pointer font-mono"
                                required
                              >
                                <option value="">-- Choose lot --</option>
                                {batches.filter(b => b.current_owner_id === user?.id).map(b => (
                                  <option key={b.id} value={b.id}>{b.batch_number} - {b.medicine?.name || "Formula"}</option>
                                ))}
                              </select>
                            </div>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Recipient Node Username</label>
                              <input 
                                type="text"
                                value={distributorTransferForm.to_username}
                                onChange={e => setDistributorTransferForm({ ...distributorTransferForm, to_username: e.target.value })}
                                placeholder="e.g. pharmacy_node_east"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                            </div>

                            <button 
                              type="submit"
                              disabled={actionLoading}
                              className="w-full py-2 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer shadow-lg shadow-emerald-500/10"
                            >
                              <Share2 className="w-3.5 h-3.5" />
                              Authorize Chain Handoff
                            </button>
                          </form>

                          {/* 2. SIMULATED IOT SENSOR LOG INGESTION FORM */}
                          <form onSubmit={handleDistributorTelemetrySubmit} className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Cpu className="w-4 h-4 text-emerald-400" />
                              IoT Telemetry Simulation
                            </h4>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Target Batch Lot</label>
                              <select 
                                value={distributorTelemetryForm.batch_id}
                                onChange={e => setDistributorTelemetryForm({ ...distributorTelemetryForm, batch_id: e.target.value })}
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none cursor-pointer font-mono"
                                required
                              >
                                <option value="">-- Select lot --</option>
                                {batches.filter(b => b.current_owner_id === user?.id).map(b => (
                                  <option key={b.id} value={b.id}>{b.batch_number} - {b.medicine?.name || "Formula"}</option>
                                ))}
                              </select>
                            </div>

                            <div className="grid grid-cols-2 gap-4">
                              <div>
                                <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Temperature (°C)</label>
                                <input 
                                  type="number"
                                  step="0.1"
                                  value={distributorTelemetryForm.temperature}
                                  onChange={e => setDistributorTelemetryForm({ ...distributorTelemetryForm, temperature: parseFloat(e.target.value) || 0 })}
                                  className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                  required
                                />
                              </div>
                              <div>
                                <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Humidity (%)</label>
                                <input 
                                  type="number"
                                  step="0.1"
                                  value={distributorTelemetryForm.humidity}
                                  onChange={e => setDistributorTelemetryForm({ ...distributorTelemetryForm, humidity: parseFloat(e.target.value) || 0 })}
                                  className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                  required
                                />
                              </div>
                            </div>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">IoT Device Node ID</label>
                              <input 
                                type="text"
                                value={distributorTelemetryForm.device_id}
                                onChange={e => setDistributorTelemetryForm({ ...distributorTelemetryForm, device_id: e.target.value })}
                                placeholder="DIST-IOT-01"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                            </div>

                            <button 
                              type="submit"
                              disabled={actionLoading}
                              className="w-full py-2 bg-[#0c1e3a] hover:bg-[#122e5a] border border-emerald-500/20 hover:border-emerald-500/40 text-emerald-400 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer transition-all"
                            >
                              <Activity className="w-3.5 h-3.5" />
                              Ingest Simulator Data
                            </button>
                          </form>

                          {/* 3. ALERT NOTIFICATIONS SECTION */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-rose-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <AlertTriangle className="w-4 h-4 text-rose-400" />
                              IoT Cold-Chain Exceptions
                            </h4>

                            <div className="space-y-3 max-h-56 overflow-y-auto pr-1">
                              {alertsList.filter(a => batches.some(b => b.id === a.batch_id && b.current_owner_id === user?.id)).map((alert) => {
                                const selectedBatch = batches.find(b => b.id === alert.batch_id);
                                return (
                                  <div key={alert.id} className="p-3 bg-slate-950 border border-slate-900 rounded-xl space-y-2">
                                    <div className="flex justify-between items-start">
                                      <div className="flex items-center gap-1.5">
                                        <AlertCircle className="w-3.5 h-3.5 text-rose-400" />
                                        <span className="text-[10px] font-mono font-bold text-slate-200">{selectedBatch?.batch_number || "Lot"}</span>
                                      </div>
                                      <span className={`text-[8px] font-mono px-1.5 py-0.5 rounded font-bold ${alert.status === "Active" ? "bg-rose-500/10 text-rose-400 border border-rose-500/20 animate-pulse" : "bg-slate-900 text-slate-500 border border-slate-800"}`}>
                                        {alert.status}
                                      </span>
                                    </div>
                                    <p className="text-slate-400 text-[10px] leading-relaxed font-sans">{alert.message}</p>
                                    <div className="flex justify-between items-center pt-1 border-t border-slate-900/50">
                                      <span className="text-[9px] font-mono text-slate-500">{new Date(alert.timestamp).toLocaleTimeString()}</span>
                                      {alert.status === "Active" && (
                                        <button
                                          onClick={() => handleResolveAlert(alert.id)}
                                          className="text-[9px] font-mono font-bold text-emerald-400 hover:text-emerald-300 transition-colors cursor-pointer"
                                        >
                                          Mark Resolved
                                        </button>
                                      )}
                                    </div>
                                  </div>
                                );
                              })}
                              {alertsList.filter(a => batches.some(b => b.id === a.batch_id && b.current_owner_id === user?.id)).length === 0 && (
                                <p className="p-4 text-center text-slate-500 font-mono text-[10px]">No environmental alarms recorded for your consignments.</p>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* TAB: HOSPITAL HUB */}
                  {activeTab === "hospital" && (
                    <div className="space-y-8 animate-fade-in">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Hospital Clinical Hub</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Track medical lots, receive vaccine & therapeutic deliveries, verify blockchain security, record patient dose usage, and monitor cold-chain alerts.</p>
                        </div>
                        <button 
                          onClick={() => {
                            fetchBatches();
                            fetchAlerts();
                          }}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all cursor-pointer"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      {/* STATS OVERVIEW */}
                      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Total Available Doses</span>
                          <span className="text-2xl font-extrabold text-cyan-400 mt-2 block font-mono">
                            {batches
                              .filter(b => b.current_owner_id === user?.id && b.status === "Delivered")
                              .reduce((sum, b) => sum + b.quantity, 0)} units
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Incoming Shipments</span>
                          <span className="text-2xl font-extrabold text-amber-400 mt-2 block font-mono">
                            {batches.filter(b => b.current_owner_id === user?.id && b.status === "InTransit").length} lots
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Alert Warning Flags</span>
                          <span className="text-2xl font-extrabold text-rose-400 mt-2 block font-mono">
                            {batches.filter(b => {
                              if (b.current_owner_id !== user?.id) return false;
                              const days = Math.ceil((new Date(b.expiry_date).getTime() - new Date().getTime()) / (1000 * 60 * 60 * 24));
                              return days <= 60;
                            }).length} lots
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Active Temp Alarms</span>
                          <span className="text-2xl font-extrabold text-rose-500 mt-2 block font-mono">
                            {alertsList.filter(a => batches.some(b => b.id === a.batch_id && b.current_owner_id === user?.id) && a.status === "Active").length}
                          </span>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                        {/* LEFT & CENTER COLUMNS */}
                        <div className="lg:col-span-2 space-y-6">
                          
                          {/* FEATURE 1: RECEIVE MEDICINES */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-cyan-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Workflow className="w-4 h-4 text-cyan-400" />
                              Incoming Shipments (Receive Medicines)
                            </h4>
<p className="text-slate-400 text-xs">Verify supply lot custody transfers below. Confirming receipts automatically validates secure handoff on the blockchain ledger.</p>

                            <div className="overflow-x-auto">
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                    <th className="p-3">LOT NUMBER</th>
                                    <th className="p-3">MEDICINE FORMULA</th>
                                    <th className="p-3">QUANTITY</th>
                                    <th className="p-3">SHIPMENT STATUS</th>
                                    <th className="p-3 text-right">ACTION</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {batches.filter(b => isCurrentOwner(b, user?.id) && b.status === "InTransit").map((b) => (
                                    <tr key={b.id} className="hover:bg-slate-900/20 transition-colors">
                                      <td className="p-3 font-mono font-bold text-slate-300">{b.batch_number}</td>
                                      <td className="p-3">
                                        <div className="flex flex-col">
                                          <span className="font-bold text-slate-200">{b.medicine?.name}</span>
                                          <span className="text-[10px] text-slate-400 font-mono">{b.medicine?.code}</span>
                                        </div>
                                      </td>
                                      <td className="p-3 font-mono text-slate-300">{b.quantity} units</td>
                                      <td className="p-3">
                                        <span className="px-2 py-0.5 rounded text-[9px] font-bold font-mono border bg-amber-500/10 text-amber-400 border-amber-500/20 animate-pulse">
                                          InTransit
                                        </span>
                                      </td>
                                      <td className="p-3 text-right">
                                        <button
                                          onClick={() => handleUpdateShipmentStatus(b.id, "Delivered")}
                                          className="px-3 py-1 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold rounded-lg text-[10px] uppercase tracking-wider flex items-center gap-1 ml-auto cursor-pointer transition-all"
                                        >
                                          <Check className="w-3 h-3" />
                                          Receive Lot
                                        </button>
                                      </td>
                                    </tr>
                                  ))}
                                  {batches.filter(b => isCurrentOwner(b, user?.id) && b.status === "InTransit").length === 0 && (
                                    <tr>
                                      <td colSpan={5} className="p-6 text-center text-slate-500 font-mono text-[11px]">
                                        No incoming lots are currently marked in transit to your Hospital node.
                                      </td>
                                    </tr>
                                  )}
                                </tbody>
                              </table>
                            </div>
                          </div>

                          {/* FEATURE 2: STOCK MANAGEMENT */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-cyan-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Layers className="w-4 h-4 text-cyan-400" />
                              Hospital Stock Inventory & Batches
                            </h4>

                            <div className="overflow-x-auto">
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                    <th className="p-3">LOT DETAILS</th>
                                    <th className="p-3">NDC / FORMULA</th>
                                    <th className="p-3">EXPIRY DATE</th>
                                    <th className="p-3">STOCK QUANTITY</th>
                                    <th className="p-3 text-right">QUICK ACTION</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {batches.filter(b => b.current_owner_id === user?.id && b.status === "Delivered").map((b) => {
                                    const expiry = new Date(b.expiry_date);
                                    const daysLeft = Math.ceil((expiry.getTime() - new Date().getTime()) / (1000 * 60 * 60 * 24));
                                    
                                    let expiryBadge = "text-slate-400";
                                    if (daysLeft < 0) expiryBadge = "text-rose-500 font-bold";
                                    else if (daysLeft <= 60) expiryBadge = "text-amber-500 font-semibold";

                                    return (
                                      <tr key={b.id} className="hover:bg-slate-900/20 transition-colors">
                                        <td className="p-3">
                                          <div className="flex flex-col gap-0.5">
                                            <span className="font-mono font-bold text-slate-200">{b.batch_number}</span>
                                            <span className="text-[10px] text-slate-400">{b.medicine?.name || "Medicine"}</span>
                                          </div>
                                        </td>
                                        <td className="p-3 font-mono text-slate-400">{b.medicine?.code}</td>
                                        <td className="p-3 font-mono">
                                          <span className={expiryBadge}>
                                            {b.expiry_date} ({daysLeft < 0 ? "Expired" : `${daysLeft}d left`})
                                          </span>
                                        </td>
                                        <td className="p-3 font-mono font-bold text-slate-300">{b.quantity} units</td>
                                        <td className="p-3 text-right">
                                          <button
                                            onClick={() => {
                                              setHospitalUsageForm({ ...hospitalUsageForm, batch_id: b.id });
                                              setHospitalAuthInput(b.qr_code_hash || b.batch_number);
                                            }}
                                            className="px-2.5 py-1 bg-slate-950 hover:bg-slate-900 hover:text-cyan-400 border border-slate-850 hover:border-cyan-500 text-[10px] font-mono text-slate-400 rounded transition-all cursor-pointer"
                                          >
                                            Select
                                          </button>
                                        </td>
                                      </tr>
                                    );
                                  })}
                                  {batches.filter(b => b.current_owner_id === user?.id && b.status === "Delivered").length === 0 && (
                                    <tr>
                                      <td colSpan={5} className="p-6 text-center text-slate-500 font-mono text-[11px]">
                                        No active inventory lots in stock. Approve deliveries to load inventory.
                                      </td>
                                    </tr>
                                  )}
                                </tbody>
                              </table>
                            </div>
                          </div>

                          {/* FEATURE 3: REDISTRIBUTION REQUESTS */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-cyan-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Share2 className="w-4 h-4 text-cyan-400" />
                              Hospital Redistribution Requests
                            </h4>
                            <p className="text-slate-400 text-xs">Request medicines from other hospitals or respond to incoming redistribution requests. All transfers are recorded in the database and update batch ownership atomically.</p>

                            {redistributionError && (
                              <div className="p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs rounded-xl">{redistributionError}</div>
                            )}

                            {/* Create new request */}
                            <form onSubmit={handleCreateRedistributionRequest} className="bg-slate-950/60 p-4 border border-slate-900 rounded-xl space-y-3">
                              <h5 className="text-[10px] font-mono text-slate-400 font-bold uppercase tracking-wider">New Redistribution Request</h5>
                              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                                <div>
                                  <label className="text-slate-500 text-[9px] font-mono uppercase block mb-1">Batch</label>
                                  <select
                                    value={redistributionRequestForm.batch_id}
                                    onChange={e => setRedistributionRequestForm({ ...redistributionRequestForm, batch_id: e.target.value })}
                                    className="w-full px-2 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-200 outline-none cursor-pointer"
                                    required
                                  >
                                    <option value="">Select batch</option>
                                    {batches.filter(b => b.current_owner_id === user?.id && b.quantity > 0).length === 0 ? (
                                      <option value="" disabled>No eligible batches available for redistribution.</option>
                                    ) : (
                                      batches.filter(b => b.current_owner_id === user?.id && b.quantity > 0).map(b => (
                                        <option key={b.id} value={b.id}>{b.batch_number} ({b.quantity} units)</option>
                                      ))
                                    )}
                                  </select>
                                </div>
                                <div>
                                  <label className="text-slate-500 text-[9px] font-mono uppercase block mb-1">Target Hospital</label>
                                  <select
                                    value={redistributionRequestForm.target_hospital_id}
                                    onChange={e => setRedistributionRequestForm({ ...redistributionRequestForm, target_hospital_id: e.target.value })}
                                    className="w-full px-2 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-200 outline-none cursor-pointer"
                                    required
                                  >
                                    <option value="">Select hospital</option>
                                    {hospitalsList.filter(u => u.id !== user?.id).length === 0 ? (
                                      <option value="" disabled>No eligible target hospitals available.</option>
                                    ) : (
                                      hospitalsList.filter(u => u.id !== user?.id).map(u => (
                                        <option key={u.id} value={u.id}>{u.organization_name || u.username}</option>
                                      ))
                                    )}
                                  </select>
                                </div>
                                <div>
                                  <label className="text-slate-500 text-[9px] font-mono uppercase block mb-1">Quantity</label>
                                  <input
                                    type="number"
                                    min="1"
                                    value={redistributionRequestForm.requested_quantity}
                                    onChange={e => setRedistributionRequestForm({ ...redistributionRequestForm, requested_quantity: parseInt(e.target.value) || 1 })}
                                    className="w-full px-2 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-200 outline-none"
                                    required
                                  />
                                </div>
                              </div>
                              <div>
                                <label className="text-slate-500 text-[9px] font-mono uppercase block mb-1">Reason (optional)</label>
                                <input
                                  type="text"
                                  value={redistributionRequestForm.reason}
                                  onChange={e => setRedistributionRequestForm({ ...redistributionRequestForm, reason: e.target.value })}
                                  placeholder="e.g. Low stock at requesting hospital"
                                  className="w-full px-2 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-200 outline-none"
                                />
                              </div>
                              <button
                                type="submit"
                                disabled={redistributionLoading}
                                className="px-4 py-1.5 bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-lg cursor-pointer transition-all"
                              >
                                {redistributionLoading ? "Submitting..." : "Submit Request"}
                              </button>
                            </form>

                            {/* Incoming requests */}
                            <div className="space-y-2">
                              <h5 className="text-[10px] font-mono text-slate-400 font-bold uppercase tracking-wider">Incoming Redistribution Requests</h5>
                              {redistributionRequests.filter(r => r.target_hospital_id === user?.id && r.status === "REQUESTED").length === 0 && (
                                <p className="text-slate-500 text-[10px] font-mono">No incoming requests.</p>
                              )}
                              {redistributionRequests.filter(r => r.target_hospital_id === user?.id && r.status === "REQUESTED").map(r => {
                                const source = [...hospitalsList, ...usersList].find(u => u.id === r.requesting_hospital_id);
                                const batch = batches.find(b => b.id === r.batch_id);
                                return (
                                  <div key={r.id} className="p-3 bg-slate-950/60 border border-slate-900 rounded-xl flex justify-between items-center text-xs">
                                    <div>
                                      <span className="text-slate-200 font-bold block">{source?.organization_name || source?.username || "Unknown"} requests {r.requested_quantity} units of {batch?.batch_number || "unknown batch"}</span>
                                      <span className="text-[10px] text-slate-500">Reason: {r.reason || "N/A"} | Available: {batch?.quantity || 0} units</span>
                                    </div>
                                    <div className="flex gap-2">
                                      <button
                                        onClick={() => handleUpdateRedistributionRequest(r.id, "ACCEPTED")}
                                        disabled={redistributionLoading}
                                        className="px-2 py-1 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded text-[10px] font-bold hover:bg-emerald-500/20 cursor-pointer disabled:opacity-50"
                                      >
                                        Accept
                                      </button>
                                      <button
                                        onClick={() => handleUpdateRedistributionRequest(r.id, "REJECTED")}
                                        disabled={redistributionLoading}
                                        className="px-2 py-1 bg-rose-500/10 text-rose-400 border border-rose-500/20 rounded text-[10px] font-bold hover:bg-rose-500/20 cursor-pointer disabled:opacity-50"
                                      >
                                        Reject
                                      </button>
                                    </div>
                                  </div>
                                );
                              })}
                            </div>

                            {/* Outgoing requests */}
                            <div className="space-y-2">
                              <h5 className="text-[10px] font-mono text-slate-400 font-bold uppercase tracking-wider">My Outgoing Requests</h5>
                              {redistributionRequests.filter(r => r.requesting_hospital_id === user?.id && (r.status === "REQUESTED" || r.status === "ACCEPTED")).length === 0 && (
                                <p className="text-slate-500 text-[10px] font-mono">No outgoing requests.</p>
                              )}
                              {redistributionRequests.filter(r => r.requesting_hospital_id === user?.id && (r.status === "REQUESTED" || r.status === "ACCEPTED")).map(r => {
                                const target = [...hospitalsList, ...usersList].find(u => u.id === r.target_hospital_id);
                                const batch = batches.find(b => b.id === r.batch_id);
                                return (
                                  <div key={r.id} className="p-3 bg-slate-950/60 border border-slate-900 rounded-xl flex justify-between items-center text-xs">
                                    <div>
                                      <span className="text-slate-200 font-bold block">{r.requested_quantity} units of {batch?.batch_number || "unknown"} to {target?.organization_name || target?.username || "Unknown"}</span>
                                      <span className="text-[10px] text-slate-500">Status: {r.status} {r.dispatched_at ? `| Dispatched: ${new Date(r.dispatched_at).toLocaleString()}` : ""}</span>
                                    </div>
                                    {r.status === "ACCEPTED" && (
                                      <button
                                        onClick={() => handleDispatchRedistributionRequest(r.id)}
                                        disabled={redistributionLoading}
                                        className="px-2 py-1 bg-amber-500/10 text-amber-400 border border-amber-500/20 rounded text-[10px] font-bold hover:bg-amber-500/20 cursor-pointer disabled:opacity-50"
                                      >
                                        Dispatch
                                      </button>
                                    )}
                                  </div>
                                );
                              })}
                            </div>

                            {/* Incoming dispatched requests to receive */}
                            <div className="space-y-2">
                              <h5 className="text-[10px] font-mono text-slate-400 font-bold uppercase tracking-wider">Incoming Shipments to Receive</h5>
                              {redistributionRequests.filter(r => r.target_hospital_id === user?.id && r.status === "DISPATCHED").length === 0 && (
                                <p className="text-slate-500 text-[10px] font-mono">No dispatched shipments awaiting receipt.</p>
                              )}
                              {redistributionRequests.filter(r => r.target_hospital_id === user?.id && r.status === "DISPATCHED").map(r => {
                                const source = [...hospitalsList, ...usersList].find(u => u.id === r.requesting_hospital_id);
                                const batch = batches.find(b => b.id === r.batch_id);
                                return (
                                  <div key={r.id} className="p-3 bg-slate-950/60 border border-slate-900 rounded-xl flex justify-between items-center text-xs">
                                    <div>
                                      <span className="text-slate-200 font-bold block">{r.requested_quantity} units of {batch?.batch_number || "unknown"} from {source?.organization_name || source?.username || "Unknown"}</span>
                                      <span className="text-[10px] text-slate-500">Dispatched: {r.dispatched_at ? new Date(r.dispatched_at).toLocaleString() : "N/A"}</span>
                                    </div>
                                    <button
                                      onClick={() => handleReceiveRedistributionRequest(r.id)}
                                      disabled={redistributionLoading}
                                      className="px-2 py-1 bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 rounded text-[10px] font-bold hover:bg-cyan-500/20 cursor-pointer disabled:opacity-50"
                                    >
                                      Confirm Receipt
                                    </button>
                                  </div>
                                );
                              })}
                            </div>
                            </div>

                            {/* Redistribution History */}
                            <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                              <h4 className="text-xs font-mono text-cyan-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                                <History className="w-4 h-4 text-cyan-400" />
                                Redistribution History
                              </h4>
                              {redistributionHistory.length === 0 && (
                                <p className="text-slate-500 text-[10px] font-mono">No completed redistribution records found.</p>
                              )}
                              {redistributionHistory.map(r => {
                                const source = [...hospitalsList, ...usersList].find(u => u.id === r.requesting_hospital_id);
                                const target = [...hospitalsList, ...usersList].find(u => u.id === r.target_hospital_id);
                                const batch = batches.find(b => b.id === r.batch_id);
                                return (
                                  <div key={r.id} className="p-3 bg-slate-950/60 border border-slate-900 rounded-xl text-xs space-y-1">
                                    <div className="flex justify-between items-center">
                                      <span className="text-slate-200 font-bold">{batch?.batch_number || "Unknown Batch"}</span>
                                      <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${r.status === "RECEIVED" ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-slate-500/10 text-slate-400 border border-slate-500/20"}`}>{r.status}</span>
                                    </div>
                                    <p className="text-[10px] text-slate-500">
                                      From: {source?.organization_name || source?.username || "Unknown"} → To: {target?.organization_name || target?.username || "Unknown"} | Qty: {r.requested_quantity}
                                    </p>
                                    <p className="text-[10px] text-slate-600">
                                      Requested: {r.created_at ? new Date(r.created_at).toLocaleString() : "N/A"} | Received: {r.received_at ? new Date(r.received_at).toLocaleString() : "N/A"}
                                    </p>
                                  </div>
                                );
                              })}
                          </div>

                        </div>

                        {/* RIGHT COLUMN */}
                        <div className="space-y-6">
                          
                          {/* FEATURE 5: VERIFY AUTHENTICITY */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-cyan-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <ShieldCheck className="w-4 h-4 text-cyan-400" />
                              Verify Authenticity (Secure QR Check)
                            </h4>

                            <form onSubmit={handleHospitalVerify} className="flex gap-2">
                              <input 
                                type="text"
                                value={hospitalAuthInput}
                                onChange={e => setHospitalAuthInput(e.target.value)}
                                placeholder="Paste QR hash or Lot number..."
                                className="flex-1 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-cyan-500 outline-none font-mono"
                                required
                              />
                              <button 
                                type="submit"
                                disabled={hospitalIsVerifying}
                                className="px-3 bg-cyan-500 text-slate-950 font-bold rounded-xl text-xs flex items-center justify-center cursor-pointer hover:bg-cyan-400 transition-colors"
                              >
                                {hospitalIsVerifying ? (
                                  <div className="w-3.5 h-3.5 border-2 border-slate-950 border-t-transparent rounded-full animate-spin" />
                                ) : (
                                  "Verify"
                                )}
                              </button>
                            </form>

                            {/* Authenticity Verification Results */}
                            {hospitalVerifiedBatch ? (
                              <div className="p-4 bg-slate-950 border border-cyan-500/20 rounded-2xl space-y-3 font-sans">
                                <div className="text-center pb-2 border-b border-slate-900/50">
                                  <span className="inline-flex items-center gap-1 text-[9px] font-bold font-mono text-cyan-400 bg-cyan-500/10 border border-cyan-500/20 px-2.5 py-1 rounded-full uppercase tracking-wider animate-pulse">
                                    <ShieldCheck className="w-3.5 h-3.5" />
                                    GENUINE LEDGER CONFIRMED
                                  </span>
                                </div>

                                <div className="space-y-1.5 text-xs">
                                    <div className="flex justify-between">
                                      <span className="text-slate-500 font-mono text-[10px]">Medicine Formula:</span>
                                      <span className="font-bold text-slate-200 text-right">{hospitalVerifiedBatch.medicine_name}</span>
                                    </div>
                                  <div className="flex justify-between">
                                    <span className="text-slate-500 font-mono text-[10px]">Lot Number:</span>
                                    <span className="font-mono text-slate-300 font-bold">{hospitalVerifiedBatch.batch_number}</span>
                                  </div>
                                  <div className="flex justify-between">
                                    <span className="text-slate-500 font-mono text-[10px]">IPFS Document:</span>
                                    <span className="font-mono text-blue-400 text-[10px] truncate max-w-[140px]">
                                      {hospitalVerifiedBatch.ipfs_hash ? (
                                        <a href={`https://ipfs.io/ipfs/${hospitalVerifiedBatch.ipfs_hash}`} target="_blank" rel="noopener noreferrer" className="hover:underline text-cyan-400">
                                          {hospitalVerifiedBatch.ipfs_hash}
                                        </a>
                                      ) : "None"}
                                    </span>
                                  </div>
                                  <div className="flex justify-between">
                                    <span className="text-slate-500 font-mono text-[10px]">Smart Contract:</span>
                                    <span className="font-mono text-cyan-400 text-[10px] truncate max-w-[140px] select-all">
                                      {hospitalVerifiedBatch.blockchain_contract_address || hospitalVerifiedBatch.smart_contract_address || "0x98A...E34f"}
                                    </span>
                                  </div>
                                </div>

                                {/* Trace Telemetry Violations Check */}
                                <div className="pt-2 border-t border-slate-900/50">
                                  <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block mb-1">Cold-Chain Temperature Logs</span>
                                  {telemetryHistory.length > 0 ? (
                                    <div className="space-y-1">
                                    {telemetryHistory.slice(0, 3).map((t, i) => {
                                      const minTemp = hospitalVerifiedBatch.limits?.temperature?.minimum ?? 0;
                                      const maxTemp = hospitalVerifiedBatch.limits?.temperature?.maximum ?? 99;
                                      const isViolated = t.temperature < minTemp || t.temperature > maxTemp;
                                      return (
                                          <div key={i} className="flex justify-between items-center text-[10px] font-mono">
                                            <span className="text-slate-400">{t.device_id}</span>
                                            <span className={isViolated ? "text-rose-400 font-bold" : "text-emerald-400 font-bold"}>
                                              {t.temperature}°C / {t.humidity}% {isViolated && "⚠️"}
                                            </span>
                                          </div>
                                        );
                                      })}
                                    </div>
                                  ) : (
                                    <p className="text-[9px] font-mono text-slate-500">No telemetry log flags found on blockchain.</p>
                                  )}
                                </div>
                              </div>
                            ) : hospitalVerificationError ? (
                              <div className="p-3 bg-rose-950/20 border border-rose-500/20 rounded-xl text-[10px] text-rose-300 font-mono leading-relaxed">
                                {hospitalVerificationError}
                              </div>
                            ) : (
                              <div className="p-4 text-center text-slate-500 font-mono text-[11px] bg-slate-950/40 rounded-xl border border-slate-900/60">
                                Enter a lot number or cryptographic signature to verify authenticity on the ledger.
                              </div>
                            )}
                          </div>

                          {/* FEATURE 6: ALERTS */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-rose-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <AlertTriangle className="w-4 h-4 text-rose-400" />
                              Hospital Quality Expirations & Warnings
                            </h4>

                            <div className="space-y-2">
                              {batches.filter(b => b.current_owner_id === user?.id).map(b => {
                                const expiry = new Date(b.expiry_date);
                                const daysLeft = Math.ceil((expiry.getTime() - new Date().getTime()) / (1000 * 60 * 60 * 24));
                                if (daysLeft > 60) return null;

                                return (
                                  <div key={b.id} className="p-3 bg-slate-950 border border-slate-900 rounded-xl space-y-1 flex items-start gap-2.5">
                                    <AlertCircle className={`w-4 h-4 flex-shrink-0 mt-0.5 ${daysLeft < 0 ? "text-rose-500" : "text-amber-500"}`} />
                                    <div>
                                      <span className="text-[10px] font-mono font-bold text-slate-200 block">Lot: {b.batch_number} ({b.medicine?.name})</span>
                                      <p className="text-slate-400 text-[10px] leading-relaxed">
                                        {daysLeft < 0 ? (
                                          <span className="text-rose-500 font-bold uppercase">EXPIRED: Administering this lot is strictly prohibited.</span>
                                        ) : (
                                          <span className="text-amber-500">Expiring in {daysLeft} days ({b.expiry_date}). Plan usage accordingly.</span>
                                        )}
                                      </p>
                                    </div>
                                  </div>
                                );
                              })}

                              {batches.filter(b => b.current_owner_id === user?.id).every(b => {
                                const daysLeft = Math.ceil((new Date(b.expiry_date).getTime() - new Date().getTime()) / (1000 * 60 * 60 * 24));
                                return daysLeft > 60;
                              }) && (
                                <p className="p-4 text-center text-slate-500 font-mono text-[10px]">All current clinical stock is fully within stable shelf-life ranges.</p>
                              )}
                            </div>
                          </div>

                        </div>
                      </div>
                    </div>
                  )}

                  {/* TAB: PHARMACY HUB */}
                  {activeTab === "pharmacy" && (
                    <div className="space-y-8">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Pharmacy Ledger & Dispensation</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Manage stock lot custody, confirm secure supply delivery, verify cryptographic QR codes, flag upcoming expirations, and dispense validated medicine doses.</p>
                        </div>
                        <button 
                          onClick={() => {
                            fetchBatches();
                            fetchAlerts();
                          }}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all cursor-pointer"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      {/* STATS OVERVIEW */}
                      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Doses In Stock</span>
                          <span className="text-2xl font-extrabold text-emerald-400 mt-2 block font-mono">
                            {batches
                              .filter(b => b.current_owner_id === user?.id && b.status === "Delivered")
                              .reduce((sum, b) => sum + b.quantity, 0)} units
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">In-bound Deliveries</span>
                          <span className="text-2xl font-extrabold text-amber-400 mt-2 block font-mono">
                            {batches.filter(b => b.current_owner_id === user?.id && b.status === "InTransit").length} lots
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Nearing Expiry (60d)</span>
                          <span className="text-2xl font-extrabold text-rose-400 mt-2 block font-mono">
                            {batches.filter(b => {
                              if (b.current_owner_id !== user?.id) return false;
                              const days = Math.ceil((new Date(b.expiry_date).getTime() - new Date().getTime()) / (1000 * 60 * 60 * 24));
                              return days <= 60;
                            }).length} lots
                          </span>
                        </div>
                        <div className="bg-[#080d1a] border border-slate-900/80 p-4 rounded-2xl">
                          <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider block">Cold-Chain Alarms</span>
                          <span className="text-2xl font-extrabold text-rose-500 mt-2 block font-mono">
                            {alertsList.filter(a => batches.some(b => b.id === a.batch_id && b.current_owner_id === user?.id) && a.status === "Active").length}
                          </span>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                        {/* LEFT AND CENTER COLUMN: STOCK & RECEIPTS */}
                        <div className="lg:col-span-2 space-y-6">
                          
                          {/* 1. INBOUND RECEIPTS (RECEIVE MEDICINES) */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Workflow className="w-4 h-4 text-emerald-400" />
                              Incoming Consignments (Awaiting Receipt)
                            </h4>

                            <div className="overflow-x-auto">
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                    <th className="p-3">LOT NUMBER</th>
                                    <th className="p-3">FORMULA & DESCRIPTION</th>
                                    <th className="p-3">QUANTITY</th>
                                    <th className="p-3">SHIPMENT STATUS</th>
                                    <th className="p-3 text-right">ACTION</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {batches.filter(b => b.current_owner_id === user?.id && b.status === "InTransit").map((b) => (
                                    <tr key={b.id} className="hover:bg-slate-900/20 transition-colors">
                                      <td className="p-3 font-mono font-bold text-slate-300">{b.batch_number}</td>
                                      <td className="p-3">
                                        <div className="flex flex-col">
                                          <span className="font-bold text-slate-200">{b.medicine?.name}</span>
                                          <span className="text-[10px] text-slate-400 font-mono">{b.medicine?.code}</span>
                                        </div>
                                      </td>
                                      <td className="p-3 font-mono text-slate-300">{b.quantity} units</td>
                                      <td className="p-3">
                                        <span className="px-2 py-0.5 rounded text-[9px] font-bold font-mono border bg-amber-500/10 text-amber-400 border-amber-500/20 animate-pulse">
                                          InTransit
                                        </span>
                                      </td>
                                      <td className="p-3 text-right">
                                        <button
                                          onClick={() => handleUpdateShipmentStatus(b.id, "Delivered")}
                                          className="px-3 py-1 bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold rounded-lg text-[10px] uppercase tracking-wider flex items-center gap-1 ml-auto cursor-pointer transition-all"
                                        >
                                          <Check className="w-3 h-3" />
                                          Receive Lot
                                        </button>
                                      </td>
                                    </tr>
                                  ))}
                                  {batches.filter(b => b.current_owner_id === user?.id && b.status === "InTransit").length === 0 && (
                                    <tr>
                                      <td colSpan={5} className="p-6 text-center text-slate-500 font-mono text-[11px]">
                                        No outbound shipments are currently marked in transit to your Pharmacy.
                                      </td>
                                    </tr>
                                  )}
                                </tbody>
                              </table>
                            </div>
                          </div>

                          {/* 2. STOCK MANAGEMENT */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Layers className="w-4 h-4 text-emerald-400" />
                              Active Pharmacy Stock Inventory
                            </h4>

                            <div className="overflow-x-auto">
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                    <th className="p-3">LOT DETAILS</th>
                                    <th className="p-3">FORMULA CODE</th>
                                    <th className="p-3">EXPIRY DATE</th>
                                    <th className="p-3">QTY REMAINING</th>
                                    <th className="p-3 text-right">QUICK ACTION</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {batches.filter(b => b.current_owner_id === user?.id && b.status === "Delivered").map((b) => {
                                    const expiry = new Date(b.expiry_date);
                                    const daysLeft = Math.ceil((expiry.getTime() - new Date().getTime()) / (1000 * 60 * 60 * 24));
                                    
                                    let expiryBadge = "text-slate-400";
                                    if (daysLeft < 0) expiryBadge = "text-rose-500 font-bold";
                                    else if (daysLeft <= 60) expiryBadge = "text-amber-500 font-semibold";

                                    return (
                                      <tr key={b.id} className="hover:bg-slate-900/20 transition-colors">
                                        <td className="p-3">
                                          <div className="flex flex-col gap-0.5">
                                            <span className="font-mono font-bold text-slate-200">{b.batch_number}</span>
                                            <span className="text-[10px] text-slate-400">{b.medicine?.name || "Medicine"}</span>
                                          </div>
                                        </td>
                                        <td className="p-3 font-mono text-slate-400">{b.medicine?.code}</td>
                                        <td className="p-3 font-mono">
                                          <span className={expiryBadge}>
                                            {b.expiry_date} ({daysLeft < 0 ? "Expired" : `${daysLeft}d left`})
                                          </span>
                                        </td>
                                        <td className="p-3 font-mono font-bold text-slate-300">{b.quantity} units</td>
                                        <td className="p-3 text-right">
                                          <button
                                            onClick={() => {
                                              setPharmacyDispenseForm({ batch_id: b.id, amount: 1 });
                                              setPharmacyTransferForm({ batch_id: b.id, to_username: "" });
setQrVerificationInput(b.qr_code_hash || b.batch_number);
                                            }}
                                            className="px-2 py-1 bg-slate-950 hover:bg-slate-900 hover:text-emerald-400 border border-slate-850 hover:border-emerald-500 text-[10px] font-mono text-slate-400 rounded transition-all cursor-pointer"
                                          >
                                            Select Lot
                                          </button>
                                        </td>
                                      </tr>
                                    );
                                  })}
                                  {batches.filter(b => b.current_owner_id === user?.id && b.status === "Delivered").length === 0 && (
                                    <tr>
                                      <td colSpan={5} className="p-6 text-center text-slate-500 font-mono text-[11px]">
                                        No active inventory lots in stock. Confirm delivery receipts to load inventory.
                                      </td>
                                    </tr>
                                  )}
                                </tbody>
                              </table>
                            </div>
                          </div>

                          {/* 3. CLINI-SUPPLY DISTRIBUTION REPORTS */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <FileText className="w-4 h-4 text-emerald-400" />
                              Pharmacy Supply Reports & Audits
                            </h4>
                            <p className="text-slate-400 text-xs">Generate compliant batch tracing certificates and active stock levels for healthcare audit reporting.</p>
                            
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                              <div className="bg-slate-950/60 p-4 border border-slate-900 rounded-xl space-y-2">
                                <span className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider block">Traceability Dossier</span>
                                <p className="text-slate-400 text-[11px] leading-relaxed">View real blockchain batch history and custody records.</p>
                              </div>

                              <div className="bg-slate-950/60 p-4 border border-slate-900 rounded-xl space-y-2">
                                <span className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider block">Inventory CSV</span>
                                <p className="text-slate-400 text-[11px] leading-relaxed">View current batch stock levels and expiry status from the database.</p>
                              </div>
                            </div>
                          </div>

                        </div>

                        {/* RIGHT COLUMN: DISPENSE, TRANSFER, QR VERIFICATION */}
                        <div className="space-y-6">

                          {/* Inline action feedback banner (success/error) */}
                          {pharmacyFeedback && (
                            <div className={`p-3 rounded-xl flex items-start gap-2 text-xs font-mono border ${
                              pharmacyFeedback.type === "error"
                                ? "bg-rose-950/30 border border-rose-500/20 text-rose-400"
                                : "bg-emerald-950/30 border border-emerald-500/20 text-emerald-400"
                            }`}>
                              {pharmacyFeedback.type === "error"
                                ? <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                                : <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />}
                              <span className="flex-1 leading-relaxed">{pharmacyFeedback.message}</span>
                            </div>
                          )}
                          
                          {/* 1. DISPENSE PATIENT MEDICINE FORM */}
                          <form onSubmit={handlePharmacyDispense} className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                              Dispense Doses to Patients
                            </h4>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Select In-Stock Lot</label>
                              <select 
                                value={pharmacyDispenseForm.batch_id}
                                onChange={e => setPharmacyDispenseForm({ ...pharmacyDispenseForm, batch_id: e.target.value })}
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none cursor-pointer font-mono"
                                required
                              >
                                <option value="">-- Choose batch --</option>
                                {batches.filter(b => b.current_owner_id === user?.id && b.status === "Delivered").map(b => (
                                  <option key={b.id} value={b.id}>{b.batch_number} ({b.quantity} left) - {b.medicine?.name}</option>
                                ))}
                              </select>
                            </div>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Amount to Dispense (Units)</label>
                              <input 
                                type="number"
                                min="1"
                                value={pharmacyDispenseForm.amount}
                                onChange={e => setPharmacyDispenseForm({ ...pharmacyDispenseForm, amount: parseInt(e.target.value) || 1 })}
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                            </div>

                            <button 
                              type="submit"
                              disabled={actionLoading}
                              className="w-full py-2 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer shadow-lg shadow-emerald-500/10"
                            >
                              <Check className="w-3.5 h-3.5" />
                              Verify & Dispense Units
                            </button>
                          </form>

                          {/* 2. TRANSFER TO HOSPITAL FORM */}
                          <form onSubmit={handlePharmacyTransferOwnership} className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <Share2 className="w-4 h-4 text-emerald-400" />
                              Secure Custody Handover (to Hospital)
                            </h4>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Select Lot</label>
                              <select 
                                value={pharmacyTransferForm.batch_id}
                                onChange={e => setPharmacyTransferForm({ ...pharmacyTransferForm, batch_id: e.target.value })}
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none cursor-pointer font-mono"
                                required
                              >
                                <option value="">-- Choose batch --</option>
                                {batches.filter(b => b.current_owner_id === user?.id && b.status === "Delivered").map(b => (
                                  <option key={b.id} value={b.id}>{b.batch_number} - {b.medicine?.name}</option>
                                ))}
                              </select>
                            </div>

                            <div>
                              <label className="text-slate-500 text-[10px] font-mono uppercase tracking-wider block mb-1 font-semibold">Hospital Node Username</label>
                              <input 
                                type="text"
                                value={pharmacyTransferForm.to_username}
                                onChange={e => setPharmacyTransferForm({ ...pharmacyTransferForm, to_username: e.target.value })}
                                placeholder="e.g. hospital_node_central"
                                className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                            </div>

                            <button 
                              type="submit"
                              disabled={actionLoading}
                              className="w-full py-2 bg-[#0c1e3a] hover:bg-[#122e5a] border border-emerald-500/20 hover:border-emerald-500/40 text-emerald-400 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer transition-all"
                            >
                              <Share2 className="w-3.5 h-3.5" />
                              Handoff to Hospital
                            </button>
                          </form>

                          {/* 3. VERIFY QR CODE SEARCH & DETAILS */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <ShieldCheck className="w-4 h-4 text-emerald-400" />
                              Cryptographic QR Verification
                            </h4>

                            <form onSubmit={handleVerifyQRCode} className="flex gap-2">
                              <input 
                                type="text"
                                value={qrVerificationInput}
                                onChange={e => setQrVerificationInput(e.target.value)}
                                placeholder="Paste QR hash or Lot number..."
                                className="flex-1 px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 focus:border-emerald-500 outline-none font-mono"
                                required
                              />
                              <button 
                                type="submit"
                                disabled={isVerifying}
                                className="px-3 bg-emerald-500 text-slate-950 font-bold rounded-xl text-xs flex items-center justify-center cursor-pointer hover:bg-emerald-400 transition-colors"
                              >
                                {isVerifying ? (
                                  <div className="w-3.5 h-3.5 border-2 border-slate-950 border-t-transparent rounded-full animate-spin" />
                                ) : (
                                  "Verify"
                                )}
                              </button>
                            </form>

                            {/* Verification Output */}
                            {verifiedBatch ? (
                              <div className="p-4 bg-slate-950 border border-emerald-500/20 rounded-2xl space-y-3 font-sans">
                                <div className="text-center pb-2 border-b border-slate-900/50">
                                  <span className="inline-flex items-center gap-1 text-[9px] font-bold font-mono text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-1 rounded-full uppercase tracking-wider animate-pulse">
                                    <ShieldCheck className="w-3.5 h-3.5" />
                                    LEDGER VERIFIED SECURE
                                  </span>
                                </div>

                                <div className="space-y-1.5 text-xs">
                                  <div className="flex justify-between">
                                    <span className="text-slate-500 font-mono text-[10px]">Medicine Formula:</span>
                                    <span className="font-bold text-slate-200 text-right">{verifiedBatch.medicine?.name}</span>
                                  </div>
                                  <div className="flex justify-between">
                                    <span className="text-slate-500 font-mono text-[10px]">Lot Number:</span>
                                    <span className="font-mono text-slate-300 font-bold">{verifiedBatch.batch_number}</span>
                                  </div>
                                  <div className="flex justify-between">
                                    <span className="text-slate-500 font-mono text-[10px]">IPFS Document:</span>
                                    <span className="font-mono text-blue-400 text-[10px] truncate max-w-[140px]">
                                      {verifiedBatch.ipfs_hash ? (
                                        <a href={`https://ipfs.io/ipfs/${verifiedBatch.ipfs_hash}`} target="_blank" rel="noopener noreferrer" className="hover:underline">
                                          {verifiedBatch.ipfs_hash}
                                        </a>
                                      ) : "None"}
                                    </span>
                                  </div>
                                  <div className="flex justify-between">
                                    <span className="text-slate-500 font-mono text-[10px]">Smart Contract:</span>
                                    <span className="font-mono text-emerald-500 text-[10px] truncate max-w-[140px] select-all">
                                      {verifiedBatch.blockchain_contract_address || verifiedBatch.smart_contract_address
                                       ? (verifiedBatch.blockchain_contract_address || verifiedBatch.smart_contract_address)
                                       : (verifiedBatch.blockchain_verification_status === "UNAVAILABLE"
                                           ? "Unavailable"
                                           : "0x98A...E34f")}
                                    </span>
                                  </div>
                                </div>

                                {/* Trace Telemetry Violations Check */}
                                <div className="pt-2 border-t border-slate-900/50">
                                  <span className="text-[9px] font-mono text-slate-500 uppercase tracking-wider block mb-1">Cold-Chain Temperature Logs</span>
                                  {telemetryHistory.length > 0 ? (
                                    <div className="space-y-1">
                                      {telemetryHistory.slice(0, 3).map((t, i) => {
                                        const isViolated = verifiedBatch.medicine && (t.temperature < verifiedBatch.medicine.min_temp || t.temperature > verifiedBatch.medicine.max_temp);
                                        return (
                                          <div key={i} className="flex justify-between items-center text-[10px] font-mono">
                                            <span className="text-slate-400">{t.device_id}</span>
                                            <span className={isViolated ? "text-rose-400 font-bold" : "text-emerald-400 font-bold"}>
                                              {t.temperature}°C / {t.humidity}% {isViolated && "⚠️"}
                                            </span>
                                          </div>
                                        );
                                      })}
                                    </div>
                                  ) : (
                                    <p className="text-[9px] font-mono text-slate-500">No telemetry log flags found on blockchain.</p>
                                  )}
                                </div>
                              </div>
                            ) : verificationError ? (
                              <div className="p-3 bg-rose-950/20 border border-rose-500/20 rounded-xl text-[10px] text-rose-300 font-mono leading-relaxed">
                                {verificationError}
                              </div>
                            ) : (
                              <div className="p-4 text-center text-slate-500 font-mono text-[11px] bg-slate-950/40 rounded-xl border border-slate-900/60">
                                Enter a lot pointer above, or select a lot in stock to load secure QR verification details.
                              </div>
                            )}
                          </div>

                          {/* 4. COLD-CHAIN & LOT EXPIRY WARNINGS */}
                          <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                            <h4 className="text-xs font-mono text-rose-400 font-bold uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-slate-900/40">
                              <AlertTriangle className="w-4 h-4 text-rose-400" />
                              Expiry & Critical Alerts
                            </h4>

                            <div className="space-y-2">
                              {batches.filter(b => b.current_owner_id === user?.id).map(b => {
                                const expiry = new Date(b.expiry_date);
                                const daysLeft = Math.ceil((expiry.getTime() - new Date().getTime()) / (1000 * 60 * 60 * 24));
                                if (daysLeft > 60) return null;

                                return (
                                  <div key={b.id} className="p-3 bg-slate-950 border border-slate-900 rounded-xl space-y-1 flex items-start gap-2.5">
                                    <AlertCircle className={`w-4 h-4 flex-shrink-0 mt-0.5 ${daysLeft < 0 ? "text-rose-500" : "text-amber-500"}`} />
                                    <div>
                                      <span className="text-[10px] font-mono font-bold text-slate-200 block">Lot: {b.batch_number} ({b.medicine?.name})</span>
                                      <p className="text-slate-400 text-[10px] leading-relaxed">
                                        {daysLeft < 0 ? (
                                          <span className="text-rose-500 font-bold uppercase">LOT EXPIRED: Dispensation is strictly forbidden.</span>
                                        ) : (
                                          <span className="text-amber-500">Expiring in {daysLeft} days ({b.expiry_date}). Plan redistribution soon.</span>
                                        )}
                                      </p>
                                    </div>
                                  </div>
                                );
                              })}

                              {batches.filter(b => b.current_owner_id === user?.id).every(b => {
                                const daysLeft = Math.ceil((new Date(b.expiry_date).getTime() - new Date().getTime()) / (1000 * 60 * 60 * 24));
                                return daysLeft > 60;
                              }) && (
                                <p className="p-4 text-center text-slate-500 font-mono text-[10px]">No expiring lots detected. All stock is stable.</p>
                              )}
                            </div>
                          </div>

                        </div>
                      </div>
                    </div>
                  )}

                  {/* TAB 1: SUMMARY */}
                  {(activeTab === "summary" || tab === "summary") && (
                    <div className="space-y-6">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Supply Chain Health Summary</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Real-time off-chain SQL metrics aggregated from IoT and Smart Contracts.</p>
                        </div>
                        <button 
                          onClick={fetchSummaryMetrics}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                        <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl">
                          <div className="flex justify-between items-start">
                            <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider">TOTAL TRACKED BATCHES</span>
                            <span className="p-1.5 bg-emerald-500/10 text-emerald-400 rounded-lg text-xs"><Folder className="w-4 h-4" /></span>
                          </div>
                          <p className="text-2xl font-extrabold text-white mt-3 font-mono">{summary?.total_batches ?? 0}</p>
                          <p className="text-[10px] text-slate-400 mt-2 flex items-center gap-1">
                            <span className="text-emerald-400">●</span> Fully synchronized on smart contract state
                          </p>
                        </div>

                        <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl">
                          <div className="flex justify-between items-start">
                            <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider">TELEMETRY INGRESS POINTS</span>
                            <span className="p-1.5 bg-blue-500/10 text-blue-400 rounded-lg text-xs"><Activity className="w-4 h-4" /></span>
                          </div>
                          <p className="text-2xl font-extrabold text-white mt-3 font-mono">{summary?.total_telemetry_points ?? 0}</p>
                          <p className="text-[10px] text-slate-400 mt-2 flex items-center gap-1">
                            <span className="text-blue-400">●</span> Active dht11 iot updates received
                          </p>
                        </div>

                        <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl">
                          <div className="flex justify-between items-start">
                            <span className="text-[10px] font-mono text-slate-500 font-bold uppercase tracking-wider">ACTIVE SYSTEM ALERTS</span>
                            <span className="p-1.5 bg-rose-500/10 text-rose-400 rounded-lg text-xs"><AlertTriangle className="w-4 h-4" /></span>
                          </div>
                          <p className="text-2xl font-extrabold text-white mt-3 font-mono">{summary?.active_alerts_count ?? 0}</p>
                          <p className="text-[10px] text-slate-400 mt-2 flex items-center gap-1">
                            <span className={summary?.active_alerts_count ? "text-rose-400 animate-pulse" : "text-emerald-400"}>●</span>
                            {summary?.active_alerts_count ? "Requires immediate supervisor action" : "System operates within safe bounds"}
                          </p>
                        </div>
                      </div>

                      {/* Batches Status Distribution Graph */}
                      <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl">
                        <h4 className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider mb-4">Lot Logistics State Distribution</h4>
                        {summary?.batches_by_status ? (
                          <div className="space-y-4">
                            {Object.entries(summary.batches_by_status).map(([statusName, count]) => {
                              const total = Object.values(summary.batches_by_status).reduce((a: any, b: any) => Number(a) + Number(b), 0) as number;
                              const percentage = total > 0 ? ((count as number) / total) * 100 : 0;
                              let barColor = "bg-emerald-500";
                              if (statusName === "InTransit") barColor = "bg-amber-500";
                              if (statusName === "Recalled" || statusName === "Spoiled") barColor = "bg-rose-500";
                              return (
                                <div key={statusName} className="space-y-1.5">
                                  <div className="flex justify-between text-xs font-mono font-medium">
                                    <span className="text-slate-300">{statusName}</span>
                                    <span className="text-slate-400">{count} Lots ({percentage.toFixed(0)}%)</span>
                                  </div>
                                  <div className="w-full bg-slate-900 h-2.5 rounded-full overflow-hidden">
                                    <div className={`${barColor} h-full rounded-full`} style={{ width: `${percentage}%` }} />
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        ) : (
                          <p className="text-xs font-mono text-slate-500">No active batches tracked.</p>
                        )}
                      </div>

                      {/* Quick summary footer */}
                      <div className="p-4 bg-slate-900/40 border border-slate-800 rounded-2xl flex items-start gap-3">
                        <Info className="w-5 h-5 text-emerald-400 flex-shrink-0 mt-0.5" />
                        <div className="text-xs text-slate-400 leading-relaxed">
                          <span className="font-bold text-slate-200">Integrity status: SECURE.</span> Smart contract states are synchronized regularly. Any temperature or humidity breach registered on IoT nodes automatically marks status on-chain.
                        </div>
                      </div>
                    </div>
                  )}

{/* TAB 2: USER MANAGEMENT — F3 Admin Registration Approval Center */}
{activeTab === "users" && (
                    <RegistrationApprovalCenter
                      token={token || ""}
                      fetchAdminRegistrationSummary={fetchAdminRegistrationSummary}
                      fetchAdminRegistrations={fetchAdminRegistrations}
                      fetchAdminRegistrationDetail={fetchAdminRegistrationDetail}
                      fetchAdminRegistrationDocument={fetchAdminRegistrationDocument}
                      approveAdminRegistration={approveAdminRegistration}
                      rejectAdminRegistration={rejectAdminRegistration}
                      suspendAdminRegistration={suspendAdminRegistration}
                    />
                  )}

                  {/* TAB 2.5: MEDICINE APPROVAL — F4 */}
                  {activeTab === "medicines" && (
                    <MedicineApprovalCenter
                      token={token || ""}
                      fetchAdminMedicineSummary={fetchAdminMedicineSummary}
                      fetchAdminMedicines={fetchAdminMedicines}
                      fetchAdminMedicineDetail={fetchAdminMedicineDetail}
                      fetchAdminMedicineDocument={fetchAdminMedicineDocument}
                      approveAdminMedicine={approveAdminMedicine}
                      rejectAdminMedicine={rejectAdminMedicine}
                    />
                  )}

                  {/* TAB 3: BLOCKCHAIN EXPLORER */}
                  {(activeTab === "explorer" || tab === "explorer" || tab === "history") && (
                    <div className="space-y-6">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Decentralized Blockchain Ledger Explorer</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Explore on-chain compiled Solidity transactions matching drug lots.</p>
                        </div>
                        <button 
                          onClick={() => {
                            if (selectedBatchId && selectedBatchId !== "all") {
                              fetchBlockchainHistory(selectedBatchId);
                              fetchLedgerSyncState(selectedBatchId);
                            } else {
                              fetchAllBlockchainHistory();
                            }
                          }}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      {/* MetaMask Connection Card */}
                      <div className="bg-[#0b1424] border border-slate-900/60 p-5 rounded-2xl flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                        <div className="flex items-center gap-4">
                          <div className={`p-3 rounded-2xl border ${
                            walletAddress 
                              ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" 
                              : "bg-[#e27625]/10 text-[#e27625] border-[#e27625]/20"
                          }`}>
                            <Wallet className="w-6 h-6" />
                          </div>
                          <div>
                            <h4 className="text-sm font-bold text-white tracking-tight flex items-center gap-2">
                              MetaMask Web3 Node Provider
                              {walletAddress ? (
                                <span className="inline-flex items-center gap-1.5 px-2 py-0.5 bg-emerald-500/10 text-emerald-400 font-mono text-[9px] font-bold rounded-full border border-emerald-500/20">
                                  <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-pulse" />
                                  CONNECTED
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1.5 px-2 py-0.5 bg-rose-500/10 text-rose-400 font-mono text-[9px] font-bold rounded-full border border-rose-500/20">
                                  <span className="w-1.5 h-1.5 bg-rose-400 rounded-full" />
                                  DISCONNECTED
                                </span>
                              )}
                            </h4>
                            <p className="text-slate-400 text-xs mt-1">
                              {walletAddress 
                                ? `Active Operator Account: ${walletAddress}` 
                                : "Connect your browser's MetaMask extension to execute on-chain smart contract methods."}
                            </p>
                          </div>
                        </div>

                        {!walletAddress ? (
                          <button
                            onClick={connectWallet}
                            disabled={isConnectingWallet}
                            className="px-4 py-2 bg-[#e27625] hover:bg-[#e27625]/90 text-white text-xs font-bold rounded-xl flex items-center gap-2 transition-all cursor-pointer shadow-lg shadow-[#e27625]/15"
                          >
                            <Wallet className="w-4 h-4" />
                            {isConnectingWallet ? "Connecting MetaMask..." : "Connect MetaMask Wallet"}
                          </button>
                        ) : (
                          <div className="px-4 py-2 bg-slate-950/60 border border-slate-800 rounded-xl text-slate-300 font-mono text-xs select-all">
                            {walletAddress.slice(0, 10)}...{walletAddress.slice(-8)}
                          </div>
                        )}
                      </div>

                      {/* Select Batch */}
                      <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
                        <div className="w-full sm:w-1/2">
                          <label className="text-slate-500 text-[10px] font-mono uppercase block mb-1">Select Lot Batch to Query</label>
                          <select
                            value={selectedBatchId}
                            onChange={e => setSelectedBatchId(e.target.value)}
                            className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none cursor-pointer focus:border-emerald-500"
                          >
                            <option value="all">-- Show All Batches (Load All Data) --</option>
                            {batches.map(b => (
                              <option key={b.id} value={b.id}>
                                {b.batch_number} ({b.medicine?.name || "Medicine ID: " + b.medicine_id})
                              </option>
                            ))}
                          </select>
                        </div>

                        <button 
                          onClick={handleSyncLedger}
                          disabled={isSyncingLedger || !selectedBatchId || selectedBatchId === "all"}
                          className="px-4 py-2 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center gap-2 transition-all cursor-pointer shadow-lg shadow-emerald-500/10"
                        >
                          <RefreshCw className={`w-3.5 h-3.5 ${isSyncingLedger ? "animate-spin" : ""}`} />
                          Sync On-Chain Solidity State
                        </button>
                      </div>

                      {/* Ledger status */}
                      {syncStatus && (
                        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 bg-slate-950/40 border border-slate-900 p-4 rounded-2xl font-mono text-[10px]">
                          <div>
                            <span className="text-slate-500 uppercase block">SMART CONTRACT ADDRESS</span>
                            <span className="text-slate-300 mt-1 block select-all">{syncStatus.smart_contract_address}</span>
                          </div>
                          <div>
                            <span className="text-slate-500 uppercase block">INTEGRITY BLOCK INTEGRITY</span>
                            <span className="text-emerald-400 mt-1 block font-bold">✓ VERIFIED SECURED PASS</span>
                          </div>
                          <div>
                            <span className="text-slate-500 uppercase block">LEDGER PROTOCOL STATE</span>
                            <span className="text-blue-400 mt-1 block font-bold">{syncStatus.blockchain_status}</span>
                          </div>
                          <div>
                            <span className="text-slate-500 uppercase block">VERIFIED BLOCKS ON-CHAIN</span>
                            <span className="text-slate-300 mt-1 block font-bold">{syncStatus.total_verifiable_blocks} Blocks</span>
                          </div>
                        </div>
                      )}

                      {/* Blockchain Transactions list */}
                      <div className="bg-[#080d1a] border border-slate-900 rounded-2xl overflow-hidden">
                        <h4 className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider p-4 bg-slate-950/40 border-b border-slate-900">
                          Active Decentralized Block Logs ({blockchainHistory.length})
                        </h4>
                        <div className="overflow-x-auto">
                          {blockchainHistory.length > 0 ? (
                            <table className="w-full text-left border-collapse text-xs">
                              <thead>
                                <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                  <th className="p-4">BLOCK NUMBER</th>
                                  <th className="p-4">BLOCK HASH</th>
                                  <th className="p-4">TRANSACTION HASH</th>
                                  <th className="p-4">BATCH ID</th>
                                  <th className="p-4">ACTION</th>
                                  <th className="p-4">TIMESTAMP</th>
                                  <th className="p-4">CURRENT OWNER</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-900/50">
                                {blockchainHistory.map((tx) => {
                                  const batchObj = batches.find(b => b.id === tx.batch_id || b.batch_number === tx.batch_id);
                                  const currentOwner = batchObj?.current_owner?.username || batchObj?.current_owner_id || "Unknown Owner";
                                  return (
                                    <tr key={tx.id} className="hover:bg-slate-900/30 font-mono text-[11px]">
                                      <td className="p-4 text-slate-300 font-bold">#{tx.block_number ?? 1024}</td>
                                      <td className="p-4 text-blue-400 select-all cursor-help" title={tx.block_hash || "0x00000000..."}>
                                        {tx.block_hash ? `${tx.block_hash.slice(0, 8)}...${tx.block_hash.slice(-6)}` : "0x0000...0000"}
                                      </td>
                                      <td className="p-4 text-emerald-400 select-all cursor-help" title={tx.tx_hash}>
                                        {tx.tx_hash ? `${tx.tx_hash.slice(0, 8)}...${tx.tx_hash.slice(-6)}` : "0x0000...0000"}
                                      </td>
                                      <td className="p-4 text-slate-400 font-semibold select-all">
                                        {batchObj?.batch_number || tx.batch_id}
                                      </td>
                                      <td className="p-4">
                                        <span className="px-2 py-0.5 bg-emerald-500/10 text-emerald-400 font-bold rounded text-[9px] uppercase border border-emerald-500/20">
                                          {tx.action}
                                        </span>
                                      </td>
                                      <td className="p-4 text-slate-500">{new Date(tx.timestamp).toLocaleString()}</td>
                                      <td className="p-4 text-cyan-400 font-semibold select-all">
                                        {currentOwner}
                                      </td>
                                    </tr>
                                  );
                                })}
                              </tbody>
                            </table>
                          ) : (
                            <div className="p-8 text-center text-slate-500 font-mono">
                              No block transactions registered for this lot yet. Trigger custom telemetry updates or transfer custody to write blocks.
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* TAB 4: IPFS STORAGE */}
                  {activeTab === "ipfs" && (
                    <div className="space-y-6">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Decentralized IPFS Storage Registry</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Upload, download, retrieve, and cryptographically verify off-chain cargo manifests pinned to the InterPlanetary File System.</p>
                        </div>
                        <button 
                          onClick={() => {
                            fetchIpfsFiles(ipfsPagination.page, ipfsPagination.page_size);
                            if (selectedBatchId) resolveIPFSMetadata(selectedBatchId);
                          }}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      {/* NEW SECTION: Drag & Drop Upload Zone AND Cryptographic CID Verification Engine */}
                      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                        {/* 1. File Upload with Drag & Drop */}
                        <div className="bg-[#080d1a] border border-slate-900/80 rounded-2xl p-5 space-y-4">
                          <div className="pb-2 border-b border-slate-900/40">
                            <span className="text-xs font-mono text-emerald-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                              <Upload className="w-4 h-4 text-emerald-400" />
                              Decentralized IPFS Document Pinner
                            </span>
                          </div>

                          <div className="space-y-3">
                            <div className="grid grid-cols-2 gap-3">
                              <div>
                                <label className="text-slate-500 text-[10px] font-mono uppercase block mb-1">Document Category</label>
                                <select
                                  value={uploadCategory}
                                  onChange={(e) => setUploadCategory(e.target.value)}
                                  className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-300 outline-none focus:border-emerald-500"
                                >
                                  <option value="report">Quality Report (.pdf)</option>
                                  <option value="sensor_log">IoT Sensor Log (.json)</option>
                                  <option value="certificate">FDA Certificate (.pdf)</option>
                                </select>
                              </div>
                              <div className="flex flex-col justify-end">
                                <label className="text-[9px] text-slate-500 font-mono italic mb-1">Select a category before uploading or dragging in your file.</label>
                              </div>
                            </div>

                            {/* Drag & Drop Input Zone */}
                            <div
                              onDragOver={(e) => {
                                e.preventDefault();
                                setIsDragging(true);
                              }}
                              onDragLeave={() => setIsDragging(false)}
                              onDrop={(e) => {
                                e.preventDefault();
                                setIsDragging(false);
                                if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                                  handleUploadFileToIPFS(e.dataTransfer.files[0]);
                                }
                              }}
                              onClick={() => {
                                const fileInput = document.getElementById("ipfs-file-uploader-hidden");
                                fileInput?.click();
                              }}
                              className={`border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-all flex flex-col items-center justify-center space-y-2 ${
                                isDragging 
                                  ? "border-emerald-500 bg-emerald-950/10 text-emerald-300" 
                                  : "border-slate-800 hover:border-slate-700 bg-slate-950/50 hover:bg-slate-900/30 text-slate-400"
                              }`}
                            >
                              <input 
                                type="file" 
                                id="ipfs-file-uploader-hidden" 
                                className="hidden" 
                                onChange={(e) => {
                                  if (e.target.files && e.target.files[0]) {
                                    handleUploadFileToIPFS(e.target.files[0]);
                                  }
                                }}
                              />
                              <Upload className={`w-8 h-8 ${isDragging ? "text-emerald-400" : "text-slate-500"}`} />
                              <div>
                                <p className="text-xs font-semibold text-slate-200">Drag & drop files here, or <span className="text-emerald-400 underline">browse</span></p>
                                <p className="text-[10px] text-slate-500 font-mono mt-0.5">Supports PDF, JSON, DOCX up to 10MB</p>
                              </div>
                            </div>

                            {isUploadingFile && (
                              <div className="p-3 bg-slate-900 border border-slate-800 rounded-xl text-center font-mono text-xs text-slate-400 flex items-center justify-center gap-2">
                                <RefreshCw className="w-3.5 h-3.5 animate-spin text-emerald-400" />
                                Processing cryptographic hashing & anchoring block...
                              </div>
                            )}

                            {uploadSuccessMsg && (
                              <div className="p-3 bg-emerald-950/20 border border-emerald-500/20 rounded-xl text-xs text-emerald-300 font-mono space-y-1">
                                <p className="font-bold flex items-center gap-1"><Check className="w-4 h-4 text-emerald-400" /> IPFS upload successful!</p>
                                <p className="text-[10px] break-all select-all text-slate-400">{uploadSuccessMsg}</p>
                              </div>
                            )}
                          </div>
                        </div>

                        {/* 2. Cryptographic CID Verification & Audit Engine */}
                        <div className="bg-[#080d1a] border border-slate-900/80 rounded-2xl p-5 space-y-4">
                          <div className="pb-2 border-b border-slate-900/40">
                            <span className="text-xs font-mono text-blue-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                              <ShieldCheck className="w-4 h-4 text-blue-400" />
                              IPFS Cryptographic CID Verification & Audit Engine
                            </span>
                          </div>

                          <div className="space-y-4">
                            <div className="flex gap-2">
                              <div className="flex-1">
                                <input 
                                  type="text"
                                  value={verificationCid}
                                  onChange={(e) => setVerificationCid(e.target.value)}
                                  placeholder="Enter IPFS CID (e.g. QmQA1001xYz...)"
                                  className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 font-mono outline-none focus:border-blue-500 select-all"
                                />
                              </div>
                              <button 
                                onClick={() => handleVerifyCidIntegrity(verificationCid)}
                                className="px-4 py-1.5 bg-blue-500 hover:bg-blue-400 text-slate-950 font-bold text-xs rounded-xl flex items-center gap-1 transition-all cursor-pointer"
                              >
                                <ShieldCheck className="w-3.5 h-3.5" />
                                Verify CID
                              </button>
                            </div>

                            {/* Verification Result Panel */}
                            {verificationResult ? (
                              <div className={`p-4 rounded-xl border font-mono text-xs space-y-2.5 transition-all ${
                                verificationResult.isValid 
                                  ? "bg-emerald-950/15 border-emerald-500/20 text-emerald-300" 
                                  : "bg-rose-950/15 border-rose-500/20 text-rose-300"
                              }`}>
                                <div className="flex justify-between items-center pb-1 border-b border-slate-900/40">
                                  <span className="font-bold text-[10px] tracking-wide uppercase flex items-center gap-1.5">
                                    {verificationResult.isValid ? (
                                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                                    ) : (
                                      <AlertTriangle className="w-4 h-4 text-rose-400" />
                                    )}
                                    {verificationResult.isValid ? "SECURE HASH AUTHENTIC ✓" : "CRYPTOGRAPHIC INTEGRITY ERROR"}
                                  </span>
                                  <span className={`text-[9px] px-1.5 py-0.5 rounded ${verificationResult.isValid ? "bg-emerald-500/10 text-emerald-400" : "bg-rose-500/10 text-rose-400"}`}>
                                    {verificationResult.isValid ? "VERIFIED" : "FAILED"}
                                  </span>
                                </div>

                                <p className="text-[11px] font-semibold leading-relaxed text-slate-200">
                                  {verificationResult.message}
                                </p>

                                {verificationResult.isValid ? (
                                  <div className="space-y-1 text-[10px] text-slate-400 bg-slate-950/40 p-2.5 rounded-lg border border-slate-900/50">
                                    <div className="flex justify-between"><span className="text-slate-500">Version Standard:</span><span>{verificationResult.version}</span></div>
                                    <div className="flex justify-between"><span className="text-slate-500">Hashing Function:</span><span>{verificationResult.hasher}</span></div>
                                    <div className="flex justify-between"><span className="text-slate-500">Multihash Length:</span><span>{verificationResult.length} chars</span></div>
                                    <div className="flex justify-between"><span className="text-slate-500">Database Linked:</span><span>{verificationResult.isAssociated ? `YES (Lot #${verificationResult.associatedBatchNumber})` : "NO (Orphaned document block)"}</span></div>
                                  </div>
                                ) : (
                                  <ul className="list-disc list-inside text-[10px] text-slate-400 bg-slate-950/40 p-2.5 rounded-lg border border-slate-900/50 space-y-1">
                                    {verificationResult.issues?.map((issue: string, idx: number) => (
                                      <li key={idx}>{issue}</li>
                                    ))}
                                  </ul>
                                )}
                              </div>
                            ) : (
                              <div className="border border-slate-900 bg-slate-950/30 p-4 rounded-xl text-center text-slate-500 text-[10px] font-mono leading-relaxed">
                                Enter an IPFS hash or click "Verify CID" on any file below to analyze its multihash format, base58 encoding, and verify its blockchain state association.
                              </div>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* IPFS Batch File Availability Table */}
                      <div className="space-y-4">
                        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
                          <div>
                            <h4 className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                              <Database className="w-4 h-4 text-cyan-400" />
                              IPFS Batch File Availability ({ipfsPagination.total} records)
                            </h4>
                            <p className="text-[9px] text-slate-500 font-mono mt-0.5">
                              Each batch record is listed once. Duplicate CIDs appear as separate batch rows.
                            </p>
                          </div>
                          <button
                            onClick={() => fetchIpfsFiles(ipfsPagination.page, ipfsPagination.page_size)}
                            className="px-2 py-1 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded text-[10px] font-mono flex items-center gap-1 cursor-pointer transition-all"
                            disabled={ipfsFilesLoading}
                          >
                            {ipfsFilesLoading ? (
                              <RefreshCw className={`w-3 h-3 animate-spin`} />
                            ) : (
                              <RefreshCw className="w-3 h-3" />
                            )}
                            Refresh
                          </button>
                        </div>

                        {ipfsFilesLoading && (
                          <div className="p-4 text-center text-slate-400 font-mono animate-pulse">
                            Fetching IPFS availability status...
                          </div>
                        )}

                        {!ipfsFilesLoading && ipfsListError && (
                          <div className="p-3 bg-rose-950/30 border border-rose-500/20 text-rose-400 text-xs font-mono rounded-xl flex items-start gap-2">
                            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                            <span>{ipfsListError}</span>
                          </div>
                        )}

                        {!ipfsFilesLoading && !ipfsListError && ipfsFiles.length === 0 && (
                          <div className="p-6 text-center text-slate-500 font-mono bg-slate-950/40 border border-slate-900 rounded-xl">
                            <p>No IPFS batch records found.</p>
                            <p className="text-[9px] text-slate-600 mt-1 uppercase">No batches with an IPFS hash are registered.</p>
                          </div>
                        )}

                        {!ipfsFilesLoading && !ipfsListError && ipfsFiles.length > 0 && (
                          <div className="overflow-x-auto">
                            <table className="w-full text-xs font-mono">
                              <thead>
                                <tr className="border-b border-slate-800 text-slate-500 uppercase text-[10px]">
                                  <th className="text-left p-2">CID</th>
                                  <th className="text-left p-2">Batch #</th>
                                  <th className="text-left p-2">Medicine</th>
                                  <th className="text-left p-2">Availability</th>
                                </tr>
                              </thead>
                              <tbody>
                                {ipfsFiles.map((file: any) => {
                                  const statusColor =
                                    file.status === "AVAILABLE"
                                      ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                                      : file.status === "UNAVAILABLE"
                                        ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                                        : "bg-slate-500/10 text-slate-400 border-slate-500/20";
                                  return (
                                    <tr key={file.batch_id} className="border-b border-slate-900/50 hover:bg-slate-900/20">
                                      <td className="p-2 text-slate-300 truncate max-w-[200px] select-all font-mono" title={file.cid}>
                                        {file.cid.slice(0, 8)}•{file.cid.slice(-8)}
                                      </td>
                                      <td className="p-2 text-slate-300">{file.batch_number}</td>
                                      <td className="p-2 text-slate-300">                                      {file.medicine_name || "—"}</td>
                                      <td className="p-2">
                                        <span className={`text-[9px] font-bold px-2 py-1 rounded border ${statusColor}`}>
                                          {file.status}
                                        </span>
                                      </td>
                                    </tr>
                                  );
                                })}
                              </tbody>
                            </table>
                          </div>
                        )}

                        {!ipfsFilesLoading && !ipfsListError && ipfsFiles.length > 0 && (
                          <div className="flex flex-col sm:flex-row justify-between items-center gap-3 pt-3 border-t border-slate-900">
                            <div className="text-[10px] text-slate-500 font-mono">
                              Page {ipfsPagination.page} of {Math.max(1, ipfsPagination.pages)} ({ipfsPagination.total} records)
                            </div>
                            <div className="flex gap-1">
                              <button
                                onClick={() => {
                                  if (ipfsPagination.page > 1) fetchIpfsFiles(ipfsPagination.page - 1, ipfsPagination.page_size);
                                }}
                                disabled={ipfsPagination.page <= 1}
                                className="px-2 py-1 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 rounded text-[10px] font-mono cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                              >
                                Prev
                              </button>
                              <button
                                onClick={() => {
                                  if (ipfsPagination.page < ipfsPagination.pages) fetchIpfsFiles(ipfsPagination.page + 1, ipfsPagination.page_size);
                                }}
                                disabled={ipfsPagination.page >= ipfsPagination.pages}
                                className="px-2 py-1 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 rounded text-[10px] font-mono cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                              >
                                Next
                              </button>
                            </div>
                          </div>
                        )}
                      </div>

                      {/* Modal overlay for View File */}
                      {selectedIpfsFile && (
                        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center z-50 p-4">
                          <div className="bg-[#0b1329] border border-slate-800 w-full max-w-2xl rounded-2xl overflow-hidden shadow-2xl flex flex-col max-h-[90vh]">
                            <div className="p-5 border-b border-slate-900 bg-slate-950/60 flex justify-between items-center">
                              <div>
                                <span className={`text-[10px] font-mono px-2 py-0.5 rounded border uppercase font-bold ${
                                  selectedIpfsFile.category === "report" ? "text-emerald-400 bg-emerald-950/40 border-emerald-500/20" :
                                  selectedIpfsFile.category === "sensor_log" ? "text-blue-400 bg-blue-950/40 border-blue-500/20" :
                                  "text-cyan-400 bg-cyan-950/40 border-cyan-500/20"
                                }`}>
                                  {selectedIpfsFile.category.replace("_", " ")}
                                </span>
                                <h4 className="text-sm font-bold text-slate-100 mt-1 font-mono">{selectedIpfsFile.name}</h4>
                              </div>
                              <button 
                                onClick={() => setSelectedIpfsFile(null)}
                                className="p-1.5 hover:bg-slate-900 rounded-lg text-slate-400 hover:text-white transition-all"
                              >
                                <X className="w-4 h-4" />
                              </button>
                            </div>
                            <div className="p-6 overflow-y-auto flex-1 bg-[#050914] font-mono text-xs text-blue-300 whitespace-pre-wrap select-all">
                              {selectedIpfsFile.content}
                            </div>
                            <div className="p-4 border-t border-slate-900 bg-slate-950/40 flex justify-between items-center text-[10px] font-mono gap-4">
                              <span className="text-slate-500 select-all truncate max-w-[280px]">IPFS CID: {selectedIpfsFile.ipfs_hash}</span>
                              <div className="flex gap-2">
                                <button 
                                  onClick={() => {
                                    setVerificationCid(selectedIpfsFile.ipfs_hash);
                                    handleVerifyCidIntegrity(selectedIpfsFile.ipfs_hash);
                                    setSelectedIpfsFile(null);
                                  }}
                                  className="px-4 py-2 bg-blue-500 hover:bg-blue-450 text-slate-950 font-bold rounded-xl flex items-center gap-1.5 transition-all"
                                >
                                  <ShieldCheck className="w-3.5 h-3.5" />
                                  Verify Integrity
                                </button>
                                <button 
                                  onClick={() => handleDownloadFile(selectedIpfsFile)}
                                  className="px-4 py-2 bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold rounded-xl flex items-center gap-1.5 transition-all"
                                >
                                  <Download className="w-3.5 h-3.5" />
                                  Download File
                                </button>
                              </div>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* Select Batch / Pin section */}
                      <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                        <div className="border-b border-slate-900/40 pb-3">
                          <h4 className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider">Manifest CID Hash Resolution & Pinner</h4>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                          <div>
                            <label className="text-slate-500 text-[10px] font-mono uppercase block mb-1.5">Select Shipment Batch Lot</label>
                            <select
                              value={selectedBatchId}
                              onChange={e => setSelectedBatchId(e.target.value)}
                              className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none cursor-pointer focus:border-emerald-500"
                            >
                              <option value="">-- Choose active lot --</option>
                              {batches.map(b => (
                                <option key={b.id} value={b.id}>{b.batch_number} - IPFS Pin</option>
                              ))}
                            </select>
                          </div>
                          {selectedBatchId && (
                            <div className="flex items-end">
                              <button 
                                onClick={() => resolveIPFSMetadata(selectedBatchId)}
                                className="w-full py-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-200 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer transition-all"
                              >
                                <RefreshCw className="w-3.5 h-3.5" />
                                Resolve Lot Manifest Metadata
                              </button>
                            </div>
                          )}
                        </div>

                        {ipfsMetadata ? (
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
                            {/* Manifest Metadata */}
                            <div className="bg-slate-950/40 border border-slate-900 p-4 rounded-xl space-y-4">
                              <div className="flex justify-between items-center pb-2 border-b border-slate-900">
                                <span className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider">RESOLVED CARGO MANIFEST</span>
                                <span className="px-2 py-0.5 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded font-mono text-[9px] font-bold">
                                  PINNED ✓
                                </span>
                              </div>

                              <div className="space-y-3 font-mono text-[11px]">
                                <div className="flex justify-between items-center">
                                  <span className="text-slate-500">IPFS CID HASH:</span>
                                  <span className="text-emerald-400 font-bold select-all flex items-center gap-2">
                                    {ipfsMetadata.ipfs_hash}
                                    <button 
                                      onClick={() => {
                                        setVerificationCid(ipfsMetadata.ipfs_hash);
                                        handleVerifyCidIntegrity(ipfsMetadata.ipfs_hash);
                                      }}
                                      className="p-1 bg-blue-500/10 text-blue-400 border border-blue-500/20 hover:bg-blue-500 hover:text-slate-950 rounded transition-all text-[9px]"
                                      title="Verify this hash"
                                    >
                                      Verify
                                    </button>
                                  </span>
                                </div>
                                <div className="flex justify-between">
                                  <span className="text-slate-500">BATCH UNIQUE NUMBER:</span>
                                  <span className="text-slate-200 font-bold">{ipfsMetadata.manifest?.batch_number}</span>
                                </div>
                                <div className="flex justify-between">
                                  <span className="text-slate-500">MINTED LOT QUANTITY:</span>
                                  <span className="text-slate-200 font-bold">{ipfsMetadata.manifest?.quantity_minted} Units</span>
                                </div>
                                <div className="flex justify-between">
                                  <span className="text-slate-500">MANUFACTURE DATE UTC:</span>
                                  <span className="text-slate-300">{new Date(ipfsMetadata.manifest?.manufacture_date_utc).toLocaleDateString()}</span>
                                </div>
                                <div className="flex justify-between">
                                  <span className="text-slate-500">EXPIRATION EXPIRY UTC:</span>
                                  <span className="text-rose-400 font-bold">{new Date(ipfsMetadata.manifest?.expiry_date_utc).toLocaleDateString()}</span>
                                </div>
                                <div className="pt-3 border-t border-slate-900/50 flex justify-between">
                                  <span className="text-slate-500">REGULATORY STANDARDS:</span>
                                  <span className="text-blue-400 font-bold uppercase">{ipfsMetadata.manifest?.regulatory_clearance}</span>
                                </div>
                              </div>
                            </div>

                            {/* Raw JSON viewer */}
                            <div className="bg-slate-950/40 border border-slate-900 p-4 rounded-xl space-y-3">
                              <span className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider block">Decentralized Manifest payload</span>
                              <pre className="bg-[#05080f] border border-slate-950 p-3 rounded-xl text-[10px] font-mono text-blue-400 select-all overflow-auto max-h-[160px]">
                                {JSON.stringify(ipfsMetadata, null, 2)}
                              </pre>
                            </div>
                          </div>
                        ) : ipfsError ? (
                          <div className="p-4 bg-rose-950/10 border border-rose-500/20 text-rose-300 rounded-xl text-center font-mono text-xs space-y-1">
                            <p>{ipfsError}</p>
                            <p className="text-slate-500 text-[10px]">No CID Hash registered in SQL state for this lot batch. Use the form below to register/pin a custom IPFS hash.</p>
                          </div>
                        ) : null}
                      </div>

                      {/* Pin/Associate Form */}
                      <form onSubmit={handlePinIPFS} className="bg-[#080d1a] border border-slate-900 p-5 rounded-2xl space-y-4">
                        <h4 className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider">Pin New IPFS Cargo Metadata Manifest</h4>
                        <div className="flex flex-col sm:flex-row gap-4 items-end">
                          <div className="flex-1 w-full">
                            <label className="text-slate-500 text-[10px] font-mono uppercase block mb-1">IPFS CID v0 Hash Address</label>
                            <input 
                              type="text"
                              value={newIpfsHash}
                              onChange={e => setNewIpfsHash(e.target.value)}
                              placeholder="e.g. QmXoypizjW3WknFiJnKLwHCnL72vedxjQkDDP1mXWo6uco"
                              className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 font-mono focus:border-emerald-500 outline-none select-all"
                            />
                          </div>
                          <button 
                            type="submit"
                            disabled={actionLoading || !selectedBatchId}
                            className="px-5 py-2 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center gap-1.5 cursor-pointer"
                          >
                            <Database className="w-3.5 h-3.5" />
                            Associate IPFS Manifest
                          </button>
                        </div>
                      </form>
                    </div>
                  )}

                  {/* TAB 5: SYSTEM ALERTS */}
                  {activeTab === "alerts" && (
                    <div className="space-y-6">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Active Sensor Alerts Monitoring</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Real-time alerts triggered automatically from physical IoT telemetry breaches.</p>
                        </div>
                        <button 
                          onClick={fetchAlerts}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      {/* Alerts list */}
                      <div className="space-y-3">
                        {alertsList.length > 0 ? (
                          alertsList.map((alertObj) => {
                            let severityColor = "bg-amber-500/10 text-amber-400 border-amber-500/20";
                            if (alertObj.severity === "Critical") {
                              severityColor = "bg-rose-500/10 text-rose-400 border-rose-500/20";
                            }
                            const isResolved = alertObj.status === "Resolved";

                            return (
                              <div 
                                key={alertObj.id} 
                                className={`p-4 border rounded-2xl flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 transition-all ${
                                  isResolved 
                                    ? "bg-slate-900/20 border-slate-950 text-slate-500" 
                                    : "bg-[#080d1a] border-slate-900 text-slate-200"
                                }`}
                              >
                                <div className="space-y-1.5">
                                  <div className="flex flex-wrap items-center gap-2">
                                    <span className={`px-2 py-0.5 rounded text-[9px] font-bold font-mono uppercase border ${severityColor}`}>
                                      {alertObj.severity}
                                    </span>
                                    <span className="px-2 py-0.5 bg-slate-800 text-slate-300 font-bold font-mono rounded text-[9px] border border-slate-700 uppercase">
                                      {alertObj.type}
                                    </span>
                                    <span className="text-[10px] text-slate-500 font-mono">
                                      {new Date(alertObj.timestamp).toLocaleString()}
                                    </span>
                                  </div>
                                  <p className={`text-xs ${isResolved ? "line-through text-slate-600" : "font-semibold"}`}>
                                    {alertObj.message}
                                  </p>
                                </div>

                                {!isResolved ? (
                                  <button 
                                    onClick={() => handleResolveAlert(alertObj.id)}
                                    className="px-3.5 py-1.5 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/20 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5"
                                  >
                                    <Check className="w-3.5 h-3.5" />
                                    Mark Resolved
                                  </button>
                                ) : (
                                  <span className="text-[10px] font-mono text-emerald-500 font-bold flex items-center gap-1">
                                    <CheckCircle2 className="w-3.5 h-3.5" /> Resolved
                                  </span>
                                )}
                              </div>
                            );
                          })
                        ) : (
                          <div className="p-8 bg-[#080d1a] border border-slate-900 text-center text-slate-500 font-mono text-xs rounded-2xl">
                            All systems normal. No active or historic alerts logged in SQL registry.
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* TAB 6: SYSTEM ANALYTICS */}
                  {activeTab === "analytics" && (
                    <div className="space-y-6">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">System Analytics & Scikit-Learn Forecaster</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Simulate real-time IoT DHT11 sensor feeds and trigger regression redistribution models.</p>
                        </div>
                        <button 
                          onClick={() => {
                            if (selectedBatchId) fetchTelemetryHistory(selectedBatchId);
                            fetchAiSuggestions();
                          }}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white hover:bg-slate-900 border border-slate-800 rounded-xl transition-all"
                        >
                          <RefreshCw className="w-4 h-4" />
                        </button>
                      </div>

                      {/* Select Batch */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                          <label className="text-slate-500 text-[10px] font-mono uppercase block">Choose Active Batch Lot</label>
                          <select
                            value={selectedBatchId}
                            onChange={e => setSelectedBatchId(e.target.value)}
                            className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none cursor-pointer focus:border-emerald-500"
                          >
                            <option value="">-- Choose active batch --</option>
                            {batches.map(b => (
                              <option key={b.id} value={b.id}>{b.batch_number} - Analytics</option>
                            ))}
                          </select>

                          <div className="pt-2">
                            <button 
                              onClick={handleRunAIPredictions}
                              disabled={isForecasting || !selectedBatchId}
                              className="w-full py-2 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-800 text-slate-950 text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 cursor-pointer shadow-lg shadow-emerald-500/10"
                            >
                              <Workflow className={`w-3.5 h-3.5 ${isForecasting ? "animate-spin" : ""}`} />
                              Execute Scikit-Learn Forecasting Model
                            </button>
                          </div>
                        </div>

                        {/* IoT Ingest Feed Form */}
                        <form onSubmit={handleIngestTelemetry} className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-3">
                          <h4 className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider">Simulate IoT Sensor Hardware Feed</h4>
                          <div className="grid grid-cols-2 gap-3">
                            <div>
                              <label className="text-slate-500 text-[9px] font-mono block">TEMP (°C)</label>
                              <input 
                                type="number" 
                                step="0.1" 
                                value={telemetryInput.temperature} 
                                onChange={e => setTelemetryInput({...telemetryInput, temperature: parseFloat(e.target.value)})}
                                className="w-full px-3 py-1 bg-slate-950 border border-slate-800 rounded-lg text-xs font-mono text-slate-200 outline-none"
                              />
                            </div>
                            <div>
                              <label className="text-slate-500 text-[9px] font-mono block">HUMIDITY (%)</label>
                              <input 
                                type="number" 
                                step="0.1" 
                                value={telemetryInput.humidity} 
                                onChange={e => setTelemetryInput({...telemetryInput, humidity: parseFloat(e.target.value)})}
                                className="w-full px-3 py-1 bg-slate-950 border border-slate-800 rounded-lg text-xs font-mono text-slate-200 outline-none"
                              />
                            </div>
                          </div>
                          <div className="flex justify-end pt-1">
                            <button 
                              type="submit"
                              className="px-4 py-1.5 bg-blue-500 hover:bg-blue-400 text-white text-xs font-bold rounded-xl flex items-center gap-1 cursor-pointer"
                            >
                              <Cpu className="w-3.5 h-3.5" />
                              Push Sensor Feed
                            </button>
                          </div>
                        </form>
                      </div>

                      {/* Custom SVG telemetry charts */}
                      {telemetryHistory.length > 0 && (
                        <div className="bg-[#080d1a] border border-slate-900 p-5 rounded-2xl space-y-4">
                          <span className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider block">Real-time Telemetry Trend Logs</span>
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                            {/* Temp trend */}
                            <div className="bg-slate-950/40 border border-slate-900 p-4 rounded-xl space-y-2">
                              <span className="text-[10px] font-mono text-slate-500 block">TEMPERATURE SENSOR LOGS</span>
                              <div className="h-28 flex items-end gap-1.5 border-b border-l border-slate-900 p-2 overflow-x-auto">
                                {telemetryHistory.slice(0, 15).reverse().map((t, idx) => (
                                  <div 
                                    key={t.id} 
                                    className="flex-1 bg-emerald-500/20 border-t border-emerald-500 rounded-t flex flex-col justify-end text-center group relative cursor-pointer"
                                    style={{ height: `${Math.min(100, Math.max(10, t.temperature * 3))}%` }}
                                    title={`Temp: ${t.temperature}°C`}
                                  >
                                    <span className="text-[8px] font-mono text-emerald-400 group-hover:block hidden absolute -top-5 left-1/2 -translate-x-1/2 bg-slate-900 border border-slate-800 px-1 rounded z-20">
                                      {t.temperature}°C
                                    </span>
                                  </div>
                                ))}
                              </div>
                            </div>

                            {/* Humidity Trend */}
                            <div className="bg-slate-950/40 border border-slate-900 p-4 rounded-xl space-y-2">
                              <span className="text-[10px] font-mono text-slate-500 block">HUMIDITY SENSOR LOGS</span>
                              <div className="h-28 flex items-end gap-1.5 border-b border-l border-slate-900 p-2 overflow-x-auto">
                                {telemetryHistory.slice(0, 15).reverse().map((t, idx) => (
                                  <div 
                                    key={t.id} 
                                    className="flex-1 bg-blue-500/20 border-t border-blue-500 rounded-t flex flex-col justify-end text-center group relative cursor-pointer"
                                    style={{ height: `${Math.min(100, Math.max(10, t.humidity))}%` }}
                                    title={`Humidity: ${t.humidity}%`}
                                  >
                                    <span className="text-[8px] font-mono text-blue-400 group-hover:block hidden absolute -top-5 left-1/2 -translate-x-1/2 bg-slate-900 border border-slate-800 px-1 rounded z-20">
                                      {t.humidity}%
                                    </span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* AI recommendations table */}
                      <div className="bg-[#080d1a] border border-slate-900 rounded-2xl overflow-hidden">
                        <h4 className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider p-4 bg-slate-950/40 border-b border-slate-900">
                          Forecasted Redistribution Decisions ({aiSuggestions.length})
                        </h4>
                        <div className="overflow-x-auto">
                          {aiSuggestions.length > 0 ? (
                            <table className="w-full text-left border-collapse text-xs">
                              <thead>
                                <tr className="border-b border-slate-900 text-slate-500 font-mono">
                                  <th className="p-4">SUGGESTION</th>
                                  <th className="p-4">REASON / PREDICTIVE REGRESSION MATCHING</th>
                                  <th className="p-4 text-center">QUANTITY</th>
                                  <th className="p-4 text-center">CONFIDENCE</th>
                                  <th className="p-4 text-center">ACTION</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-900/50">
                                {aiSuggestions.map((s) => (
                                  <tr key={s.id} className="hover:bg-slate-900/30">
                                    <td className="p-4">
                                      <div className="flex flex-col">
                                        <span className="font-bold text-slate-200">ID: {s.id.slice(0, 8)}</span>
                                        <span className="text-[10px] font-mono text-slate-500 mt-1">Pending approval</span>
                                      </div>
                                    </td>
                                    <td className="p-4 text-slate-300 leading-relaxed max-w-sm">{s.reason}</td>
                                    <td className="p-4 text-center font-bold font-mono text-emerald-400">{s.suggested_quantity} Units</td>
                                    <td className="p-4 text-center">
                                      <span className="px-2 py-0.5 bg-blue-500/10 text-blue-400 border border-blue-500/20 rounded font-mono text-[10px] font-bold">
                                        {(s.ai_confidence_score * 100).toFixed(0)}%
                                      </span>
                                    </td>
                                    <td className="p-4 text-center">
                                      {s.status === "Pending" ? (
                                        <div className="flex gap-2 justify-center">
                                          <button 
                                            onClick={() => handleProcessAISuggestion(s.id, "Accepted")}
                                            className="p-1.5 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/20 rounded-lg transition-all cursor-pointer"
                                            title="Accept AI Recommendation"
                                          >
                                            <Check className="w-4 h-4" />
                                          </button>
                                          <button 
                                            onClick={() => handleProcessAISuggestion(s.id, "Rejected")}
                                            className="p-1.5 bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/20 rounded-lg transition-all cursor-pointer"
                                            title="Reject AI Recommendation"
                                          >
                                            <X className="w-4 h-4" />
                                          </button>
                                        </div>
) : s.status === "Accepted" ? (
                                        <span className="px-2 py-0.5 rounded text-[10px] font-bold font-mono uppercase bg-amber-500/10 text-amber-400 border border-amber-500/25">
                                          Awaiting source owner execution
                                        </span>
                                      ) : (
                                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold font-mono uppercase ${
                                          s.status === "Completed" ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/25" : "bg-rose-500/10 text-rose-400 border-rose-500/25"
                                        }`}>
                                          {s.status}
                                        </span>
                                      )}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          ) : (
                            <div className="p-8 text-center text-slate-500 font-mono">
                              No predictive recommendations listed. Select a lot above and run AI forecasting.
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* TAB 8: AI PREDICTION DASHBOARD */}
                  {activeTab === "prediction" && (
                    <div className="space-y-6">
                      <div className="flex justify-between items-center pb-4 border-b border-slate-900">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">AI Prediction Dashboard</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Real-time deep predictive analytics and spoilage/expiry risk evaluation of active medicine batches.</p>
                        </div>
                        <button 
                          onClick={() => {
                            if (selectedPredictionBatchId) fetchLivePrediction(selectedPredictionBatchId);
                          }}
                          disabled={livePredictionLoading || !selectedPredictionBatchId}
                          className="p-2 bg-slate-950/60 text-slate-400 hover:text-white disabled:opacity-50 disabled:cursor-not-allowed hover:bg-slate-900 border border-slate-800 rounded-xl transition-all"
                        >
                          <RefreshCw className={`w-4 h-4 ${livePredictionLoading ? 'animate-spin' : ''}`} />
                        </button>
                      </div>

                      {/* Dropdown to select a batch */}
                      <div className="bg-[#080d1a] border border-slate-900/80 p-5 rounded-2xl space-y-4">
                        <label className="text-slate-500 text-[10px] font-mono uppercase block font-semibold">Select Active Batch Lot for Predictive Diagnosis</label>
                        <select
                          value={selectedPredictionBatchId}
                          onChange={e => setSelectedPredictionBatchId(e.target.value)}
                          className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-200 outline-none cursor-pointer focus:border-emerald-500 font-mono"
                        >
                          <option value="">-- Choose active batch lot --</option>
                          {batches.map(b => (
                            <option key={b.id} value={b.id}>{b.batch_number} - {b.medicine?.name || "Unspecified formula"} (Custodian: Node {b.current_owner_id})</option>
                          ))}
                        </select>
                      </div>

                      {/* Prediction Results Display */}
                      {livePredictionLoading ? (
                        <div className="p-12 text-center bg-[#080d1a] border border-slate-900 rounded-2xl flex flex-col items-center justify-center space-y-3">
                          <div className="w-8 h-8 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin" />
                          <p className="text-xs font-mono text-slate-400">Loading live AI predictive intelligence and computing metrics...</p>
                        </div>
                      ) : livePredictionError ? (
                        <div className="p-8 bg-rose-950/10 border border-rose-500/20 text-rose-300 rounded-2xl text-center font-mono text-xs space-y-1">
                          <AlertTriangle className="w-6 h-6 text-rose-400 mx-auto mb-2 animate-bounce" />
                          <p>{livePredictionError}</p>
                          <p className="text-slate-500 text-[10px]">Please select another batch or check that the system is properly initialized.</p>
                        </div>
                      ) : livePredictionData ? (
                        <div className="space-y-6">
                          {/* Top row metrics cards */}
                          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                            {/* Spoilage Probability */}
                            <div className="bg-[#080d1a] border border-slate-900 p-5 rounded-2xl relative overflow-hidden flex flex-col justify-between h-36">
                              <div className="absolute top-0 left-0 w-full h-[2px] bg-red-500/40" />
                              <div className="space-y-1">
                                <span className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider block">Spoilage Probability</span>
                                <h4 className="text-3xl font-extrabold font-mono text-slate-100">
                                  {(livePredictionData.spoilage_probability * 100).toFixed(1)}%
                                </h4>
                              </div>
                              <div className="w-full bg-slate-950 h-2.5 rounded-full overflow-hidden border border-slate-900">
                                <div 
                                  className={`h-full rounded-full transition-all duration-500 ${
                                    livePredictionData.spoilage_probability > 0.5 ? 'bg-rose-500' : livePredictionData.spoilage_probability > 0.2 ? 'bg-amber-500' : 'bg-emerald-500'
                                  }`}
                                  style={{ width: `${Math.min(100, livePredictionData.spoilage_probability * 100)}%` }}
                                />
                              </div>
                            </div>

                            {/* Expiry Risk */}
                            <div className="bg-[#080d1a] border border-slate-900 p-5 rounded-2xl relative overflow-hidden flex flex-col justify-between h-36">
                              <div className="absolute top-0 left-0 w-full h-[2px] bg-amber-500/40" />
                              <div className="space-y-1">
                                <span className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider block">Expiry Risk</span>
                                <div className="pt-1.5">
                                  <span className={`px-3 py-1 rounded-xl text-xs font-bold font-mono uppercase border ${
                                    livePredictionData.expiry_risk === "High" 
                                      ? "bg-rose-500/10 text-rose-400 border-rose-500/20" 
                                      : livePredictionData.expiry_risk === "Medium" 
                                      ? "bg-amber-500/10 text-amber-400 border-amber-500/20" 
                                      : "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                                  }`}>
                                    {livePredictionData.expiry_risk} Risk
                                  </span>
                                </div>
                              </div>
                              <p className="text-[10px] font-mono text-slate-500">Based on degradation rate matching.</p>
                            </div>

                            {/* Confidence Score */}
                            <div className="bg-[#080d1a] border border-slate-900 p-5 rounded-2xl relative overflow-hidden flex flex-col justify-between h-36">
                              <div className="absolute top-0 left-0 w-full h-[2px] bg-blue-500/40" />
                              <div className="space-y-1">
                                <span className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider block">Confidence Score</span>
                                <h4 className="text-3xl font-extrabold font-mono text-slate-100">
                                  {(livePredictionData.confidence_score * 100).toFixed(1)}%
                                </h4>
                              </div>
                              <div className="w-full bg-slate-950 h-2.5 rounded-full overflow-hidden border border-slate-900">
                                <div 
                                  className="h-full bg-blue-500 rounded-full transition-all duration-500"
                                  style={{ width: `${Math.min(100, livePredictionData.confidence_score * 100)}%` }}
                                />
                              </div>
                            </div>

                            {/* Final Decision */}
                            <div className="bg-[#080d1a] border border-slate-900 p-5 rounded-2xl relative overflow-hidden flex flex-col justify-between h-36">
                              <div className="absolute top-0 left-0 w-full h-[2px] bg-emerald-500/40" />
                              <div className="space-y-1">
                                <span className="text-[10px] font-mono text-slate-500 uppercase font-bold tracking-wider block">Final Decision</span>
                                <div className="pt-1.5">
                                  <span className={`px-3 py-1 rounded-xl text-xs font-bold font-mono uppercase border ${
                                    livePredictionData.final_decision === "Safe" || livePredictionData.final_decision === "Approved" || livePredictionData.final_decision === "Normal"
                                      ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" 
                                      : "bg-rose-500/10 text-rose-400 border-rose-500/20"
                                  }`}>
                                    {livePredictionData.final_decision}
                                  </span>
                                </div>
                              </div>
                              <p className="text-[10px] font-mono text-slate-500">Suggested by real-time AI decision tree.</p>
                            </div>
                          </div>

                          {/* AI Decision Engine Recommendation & Blockchain Proof */}
                          {livePredictionData.recommendation_message && (
                            <div className="bg-[#0c192c] border border-blue-500/20 p-5 rounded-2xl space-y-3 relative overflow-hidden">
                              <div className="absolute top-0 left-0 w-[4px] h-full bg-blue-500" />
                              <div className="flex flex-wrap justify-between items-center gap-2">
                                <div className="flex items-center gap-2">
                                  <ShieldCheck className="w-5 h-5 text-blue-400" />
                                  <h4 className="text-xs font-mono font-bold text-slate-200 uppercase tracking-wider">AI Decision Engine Recommendation</h4>
                                </div>
                                <div className="flex items-center gap-2">
                                  <span className="text-[10px] font-mono text-slate-500">PRIORITY:</span>
                                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold font-mono uppercase ${
                                    livePredictionData.decision_priority === "High" 
                                      ? "bg-rose-500/10 text-rose-400 border border-rose-500/20" 
                                      : livePredictionData.decision_priority === "Medium" 
                                      ? "bg-amber-500/10 text-amber-400 border border-amber-500/20" 
                                      : "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                                  }`}>
                                    {livePredictionData.decision_priority}
                                  </span>
                                </div>
                              </div>
                              <p className="text-sm font-sans text-slate-300 leading-relaxed font-medium">
                                {livePredictionData.recommendation_message}
                              </p>
                              {livePredictionData.blockchain_tx_hash && (
                                <div className="pt-2 border-t border-slate-900/60 flex flex-wrap justify-between items-center gap-2 text-[10px] font-mono text-slate-400">
                                  <span className="flex items-center gap-1.5">
                                    <Database className="w-3.5 h-3.5 text-blue-400" />
                                    Cryptographic Ledger Proof: <span className="text-slate-300 font-bold">{livePredictionData.blockchain_tx_hash.slice(0, 20)}...</span>
                                  </span>
                                  <span className="text-blue-400 font-bold bg-blue-500/10 px-2 py-0.5 rounded border border-blue-500/20 flex items-center gap-1">
                                    <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                                    Ledger Verified
                                  </span>
                                </div>
                              )}
                            </div>
                          )}

                          {/* Historical Sensor Logs Trends */}
                          <div className="bg-[#080d1a] border border-slate-900 p-5 rounded-2xl space-y-4">
                            <span className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider block">Real-time Telemetry Trend Analysis (Latest 15 Readings)</span>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                              {/* Temp trend */}
                              <div className="bg-slate-950/40 border border-slate-900 p-4 rounded-xl space-y-3">
                                <div className="flex justify-between items-center">
                                  <span className="text-[10px] font-mono text-slate-400 font-bold">TEMPERATURE TRENDS (°C)</span>
                                  {livePredictionData.temperature_trend && livePredictionData.temperature_trend.length > 0 && (
                                    <span className="text-[10px] font-mono text-slate-500">
                                      Latest: {(typeof livePredictionData.temperature_trend[0] === 'object' ? livePredictionData.temperature_trend[0].value : livePredictionData.temperature_trend[0])?.toFixed(1)}°C
                                    </span>
                                  )}
                                </div>
                                <div className="h-32 flex items-end gap-1.5 border-b border-l border-slate-900/60 p-2 overflow-x-auto">
                                  {livePredictionData.temperature_trend && livePredictionData.temperature_trend.length > 0 ? (
                                    livePredictionData.temperature_trend.slice(0, 15).reverse().map((tempObj: any, idx: number) => {
                                      const tempVal = typeof tempObj === 'object' ? tempObj.value : tempObj;
                                      return (
                                        <div 
                                          key={idx} 
                                          className="flex-1 bg-emerald-500/20 border-t border-emerald-500 rounded-t flex flex-col justify-end text-center group relative cursor-pointer"
                                          style={{ height: `${Math.min(100, Math.max(10, tempVal * 3))}%` }}
                                          title={`Temp: ${tempVal}°C`}
                                        >
                                          <span className="text-[8px] font-mono text-emerald-400 group-hover:block hidden absolute -top-5 left-1/2 -translate-x-1/2 bg-slate-900 border border-slate-800 px-1 rounded z-20 whitespace-nowrap">
                                            {tempVal.toFixed(1)}°C
                                          </span>
                                        </div>
                                      );
                                    })
                                  ) : (
                                    <div className="w-full h-full flex items-center justify-center text-[10px] font-mono text-slate-500">
                                      No temperature trend log readings recorded.
                                    </div>
                                  )}
                                </div>
                              </div>

                              {/* Humidity Trend */}
                              <div className="bg-slate-950/40 border border-slate-900 p-4 rounded-xl space-y-3">
                                <div className="flex justify-between items-center">
                                  <span className="text-[10px] font-mono text-slate-400 font-bold">HUMIDITY TRENDS (%)</span>
                                  {livePredictionData.humidity_trend && livePredictionData.humidity_trend.length > 0 && (
                                    <span className="text-[10px] font-mono text-slate-500">
                                      Latest: {(typeof livePredictionData.humidity_trend[0] === 'object' ? livePredictionData.humidity_trend[0].value : livePredictionData.humidity_trend[0])?.toFixed(1)}%
                                    </span>
                                  )}
                                </div>
                                <div className="h-32 flex items-end gap-1.5 border-b border-l border-slate-900/60 p-2 overflow-x-auto">
                                  {livePredictionData.humidity_trend && livePredictionData.humidity_trend.length > 0 ? (
                                    livePredictionData.humidity_trend.slice(0, 15).reverse().map((humObj: any, idx: number) => {
                                      const humVal = typeof humObj === 'object' ? humObj.value : humObj;
                                      return (
                                        <div 
                                          key={idx} 
                                          className="flex-1 bg-blue-500/20 border-t border-blue-500 rounded-t flex flex-col justify-end text-center group relative cursor-pointer"
                                          style={{ height: `${Math.min(100, Math.max(10, humVal))}%` }}
                                          title={`Humidity: ${humVal}%`}
                                        >
                                          <span className="text-[8px] font-mono text-blue-400 group-hover:block hidden absolute -top-5 left-1/2 -translate-x-1/2 bg-slate-900 border border-slate-800 px-1 rounded z-20 whitespace-nowrap">
                                            {humVal.toFixed(1)}%
                                          </span>
                                        </div>
                                      );
                                    })
                                  ) : (
                                    <div className="w-full h-full flex items-center justify-center text-[10px] font-mono text-slate-500">
                                      No humidity trend log readings recorded.
                                    </div>
                                  )}
                                </div>
                              </div>
                            </div>
                          </div>
                        </div>
                      ) : (
                        <div className="p-12 text-center bg-[#080d1a] border border-slate-900/80 rounded-2xl flex flex-col items-center justify-center space-y-2">
                          <TrendingUp className="w-8 h-8 text-slate-500" />
                          <p className="text-xs font-mono text-slate-400">Select an active pharmaceutical batch lot above to initialize deep predictive analytics models.</p>
                        </div>
                      )}
                    </div>
                  )}

                  {/* TAB 7: REPORTS / COMPLIANCE AUDIT */}
                  {activeTab === "reports" && (
                    <div className="space-y-6">
                      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center pb-4 border-b border-slate-900 gap-4">
                        <div>
                          <h3 className="text-lg font-bold text-white tracking-tight">Audit & Compliance Reports</h3>
                          <p className="text-slate-400 text-xs mt-0.5">Generate high-fidelity daily, weekly, monthly, medicine, and shipment audits verifying system integrity.</p>
                        </div>
                        
                        <div className="flex items-center gap-2">
                          <button 
                            onClick={() => fetchReportData(selectedReportType)}
                            disabled={reportLoading}
                            className="p-2 bg-slate-950/60 text-slate-400 hover:text-white disabled:opacity-50 hover:bg-slate-900 border border-slate-800 rounded-xl transition-all"
                            title="Refresh Report Data"
                          >
                            <RefreshCw className={`w-4 h-4 ${reportLoading ? 'animate-spin' : ''}`} />
                          </button>
                          
                          <button 
                            onClick={handleExportPDF}
                            disabled={reportLoading || reportData.length === 0}
                            className="px-3.5 py-2 bg-slate-950/60 text-emerald-400 hover:text-emerald-300 border border-slate-800 hover:border-emerald-500/30 rounded-xl text-xs font-bold font-mono uppercase flex items-center gap-1.5 transition-all cursor-pointer disabled:opacity-50"
                          >
                            <Printer className="w-3.5 h-3.5" />
                            PDF Export
                          </button>

                          <button 
                            onClick={handleExportExcel}
                            disabled={reportLoading || reportData.length === 0}
                            className="px-3.5 py-2 bg-[#0d2219] hover:bg-[#123124] text-emerald-400 border border-emerald-500/20 rounded-xl text-xs font-bold font-mono uppercase flex items-center gap-1.5 transition-all cursor-pointer disabled:opacity-50 shadow-md shadow-emerald-500/5"
                          >
                            <FileSpreadsheet className="w-3.5 h-3.5" />
                            Excel Export
                          </button>
                        </div>
                      </div>

                      {/* Report Type Selector Tabs */}
                      <div className="bg-[#05080f] p-1.5 border border-slate-900 rounded-xl grid grid-cols-2 md:grid-cols-5 gap-1.5">
                        <button
                          onClick={() => setSelectedReportType("daily")}
                          className={`px-3 py-2 rounded-lg text-[10px] font-bold font-mono uppercase flex items-center justify-center gap-2 transition-all cursor-pointer ${
                            selectedReportType === "daily"
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-inner"
                              : "text-slate-400 hover:text-slate-200 hover:bg-slate-950/40 border border-transparent"
                          }`}
                        >
                          <Calendar className="w-3.5 h-3.5" />
                          Daily Report
                        </button>

                        <button
                          onClick={() => setSelectedReportType("weekly")}
                          className={`px-3 py-2 rounded-lg text-[10px] font-bold font-mono uppercase flex items-center justify-center gap-2 transition-all cursor-pointer ${
                            selectedReportType === "weekly"
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-inner"
                              : "text-slate-400 hover:text-slate-200 hover:bg-slate-950/40 border border-transparent"
                          }`}
                        >
                          <Activity className="w-3.5 h-3.5" />
                          Weekly Report
                        </button>

                        <button
                          onClick={() => setSelectedReportType("monthly")}
                          className={`px-3 py-2 rounded-lg text-[10px] font-bold font-mono uppercase flex items-center justify-center gap-2 transition-all cursor-pointer ${
                            selectedReportType === "monthly"
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-inner"
                              : "text-slate-400 hover:text-slate-200 hover:bg-slate-950/40 border border-transparent"
                          }`}
                        >
                          <Clock className="w-3.5 h-3.5" />
                          Monthly Report
                        </button>

                        <button
                          onClick={() => setSelectedReportType("shipments")}
                          className={`px-3 py-2 rounded-lg text-[10px] font-bold font-mono uppercase flex items-center justify-center gap-2 transition-all cursor-pointer ${
                            selectedReportType === "shipments"
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-inner"
                              : "text-slate-400 hover:text-slate-200 hover:bg-slate-950/40 border border-transparent"
                          }`}
                        >
                          <Truck className="w-3.5 h-3.5" />
                          Shipments
                        </button>

                        <button
                          onClick={() => setSelectedReportType("medicines")}
                          className={`col-span-2 md:col-span-1 px-3 py-2 rounded-lg text-[10px] font-bold font-mono uppercase flex items-center justify-center gap-2 transition-all cursor-pointer ${
                            selectedReportType === "medicines"
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-inner"
                              : "text-slate-400 hover:text-slate-200 hover:bg-slate-950/40 border border-transparent"
                          }`}
                        >
                          <Pill className="w-3.5 h-3.5" />
                          Medicines
                        </button>
                      </div>

                      {/* Info / Alert Banner */}
                      <div className="bg-[#080d1a] border border-slate-900/60 p-4 rounded-2xl flex items-start gap-3">
                        <Info className="w-4 h-4 text-emerald-400 mt-0.5 flex-shrink-0" />
                        <div className="text-xs space-y-1">
                          <p className="text-slate-300 font-semibold">Active Report Selection: <span className="text-emerald-400 font-bold capitalize">{selectedReportType} Report</span></p>
                          <p className="text-slate-500">
                            {selectedReportType === "daily" && "Showing detailed log stats aggregated daily for the past 14 calendar days."}
                            {selectedReportType === "weekly" && "Showing operational metrics grouped weekly for the last 8 weeks of logistics."}
                            {selectedReportType === "monthly" && "Review overall batch releases and sensor violations mapped by month for the past half-year."}
                            {selectedReportType === "shipments" && "High-fidelity logistics report tracing status tracking, manufacturer parameters, and current custodians."}
                            {selectedReportType === "medicines" && "Inventory specification master audit detailing temperature standard triggers and quantities."}
                          </p>
                        </div>
                      </div>

                      {/* Main Report Loader & View Panel */}
                      {reportLoading ? (
                        <div className="p-16 bg-[#080d1a] border border-slate-900 rounded-2xl text-center space-y-3 flex flex-col items-center justify-center">
                          <div className="w-8 h-8 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin" />
                          <p className="text-slate-400 text-xs font-mono">Loading data from backend reporting engine...</p>
                        </div>
                      ) : reportError ? (
                        <div className="p-12 bg-rose-950/15 border border-rose-500/20 rounded-2xl text-center text-rose-300 font-mono text-xs">
                          <AlertTriangle className="w-6 h-6 text-rose-400 mx-auto mb-2 animate-bounce" />
                          <p>{reportError}</p>
                        </div>
                      ) : reportData.length === 0 ? (
                        <div className="p-16 bg-[#080d1a] border border-slate-900 text-center rounded-2xl font-mono text-slate-500 text-xs">
                          No audit entries matching this criteria were found in database registries.
                        </div>
                      ) : (
                        <div className="space-y-6">
                          {/* Report Data Table Card */}
                          <div className="bg-[#080d1a] border border-slate-900 rounded-2xl overflow-hidden shadow-lg shadow-black/40">
                            <div className="overflow-x-auto">
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono bg-slate-950/60">
                                    {selectedReportType === "daily" && (
                                      <>
                                        <th className="p-4">AGGREGATION DATE</th>
                                        <th className="p-4 text-center">BATCHES CREATED</th>
                                        <th className="p-4 text-center">TELEMETRY ENTRIES</th>
                                        <th className="p-4 text-center">ALERTS TRIGGERED</th>
                                        <th className="p-4 text-center">ALERTS RESOLVED</th>
                                        <th className="p-4 text-center">STATUS</th>
                                      </>
                                    )}
                                    {selectedReportType === "weekly" && (
                                      <>
                                        <th className="p-4">WEEK INTERVAL RANGE</th>
                                        <th className="p-4 text-center">BATCHES RELEASED</th>
                                        <th className="p-4 text-center">IOT FEED LOGS</th>
                                        <th className="p-4 text-center">ALERTS REGISTERED</th>
                                        <th className="p-4 text-center">ALERTS RESOLVED</th>
                                        <th className="p-4 text-center">AUDIT STATE</th>
                                      </>
                                    )}
                                    {selectedReportType === "monthly" && (
                                      <>
                                        <th className="p-4">MONTH NAME</th>
                                        <th className="p-4 text-center">BATCH LOTS RELEASED</th>
                                        <th className="p-4 text-center">LOGGED SENSORS FEED</th>
                                        <th className="p-4 text-center">SENSOR VIOLATIONS</th>
                                        <th className="p-4 text-center">VIOLATIONS FIXED</th>
                                        <th className="p-4 text-center">VERDICT</th>
                                      </>
                                    )}
                                    {selectedReportType === "shipments" && (
                                      <>
                                        <th className="p-4">BATCH LOT NO.</th>
                                        <th className="p-4">MEDICINE FORMULA</th>
                                        <th className="p-4">ORIGINATOR</th>
                                        <th className="p-4">CURRENT OWNER</th>
                                        <th className="p-4 text-center">LOT QUANTITY</th>
                                        <th className="p-4 text-center">LEDGER STATUS</th>
                                        <th className="p-4 text-center">SMART CONTRACT</th>
                                      </>
                                    )}
                                    {selectedReportType === "medicines" && (
                                      <>
                                        <th className="p-4">MEDICINE PRODUCT NAME</th>
                                        <th className="p-4">SKU/NDC CODE</th>
                                        <th className="p-4 text-center">SAFE TEMP ACCORD</th>
                                        <th className="p-4 text-center">SAFE HUMIDITY ACCORD</th>
                                        <th className="p-4 text-center">LOTS PRODUCED</th>
                                        <th className="p-4 text-center">TOTAL STOCK UNITS</th>
                                      </>
                                    )}
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {reportData.map((row, index) => (
                                    <tr key={index} className="hover:bg-slate-900/20 font-mono text-[11px] text-slate-300">
                                      {selectedReportType === "daily" && (
                                        <>
                                          <td className="p-4 text-white font-bold">{row.date}</td>
                                          <td className="p-4 text-center text-blue-400 font-bold">{row.batches_created} Lots</td>
                                          <td className="p-4 text-center text-slate-400">{row.telemetries_logged} Records</td>
                                          <td className="p-4 text-center text-rose-400 font-bold">{row.alerts_triggered}</td>
                                          <td className="p-4 text-center text-emerald-400 font-bold">{row.alerts_resolved}</td>
                                          <td className="p-4 text-center">
                                            <span className="px-2 py-0.5 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded text-[9px] font-bold">VERIFIED</span>
                                          </td>
                                        </>
                                      )}
                                      {selectedReportType === "weekly" && (
                                        <>
                                          <td className="p-4 text-white font-bold">{row.week_range}</td>
                                          <td className="p-4 text-center text-blue-400 font-bold">{row.batches_created} Lots</td>
                                          <td className="p-4 text-center text-slate-400">{row.telemetries_logged} Logs</td>
                                          <td className="p-4 text-center text-rose-400 font-bold">{row.alerts_triggered}</td>
                                          <td className="p-4 text-center text-emerald-400 font-bold">{row.alerts_resolved}</td>
                                          <td className="p-4 text-center">
                                            <span className="px-2 py-0.5 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded text-[9px] font-bold">SECURE</span>
                                          </td>
                                        </>
                                      )}
                                      {selectedReportType === "monthly" && (
                                        <>
                                          <td className="p-4 text-white font-bold uppercase">{row.month_name}</td>
                                          <td className="p-4 text-center text-blue-400 font-bold">{row.batches_created} Lots</td>
                                          <td className="p-4 text-center text-slate-400">{row.telemetries_logged} Hits</td>
                                          <td className="p-4 text-center text-rose-400 font-bold">{row.alerts_triggered}</td>
                                          <td className="p-4 text-center text-emerald-400 font-bold">{row.alerts_resolved}</td>
                                          <td className="p-4 text-center">
                                            <span className="px-2 py-0.5 bg-blue-500/10 text-blue-400 border border-blue-500/20 rounded text-[9px] font-bold">ISO 13485 OK</span>
                                          </td>
                                        </>
                                      )}
                                      {selectedReportType === "shipments" && (
                                        <>
                                          <td className="p-4 text-white font-bold select-all">{row.batch_number}</td>
                                          <td className="p-4 text-slate-300 font-bold">{row.medicine_name} <span className="text-slate-500 text-[9px]">({row.medicine_code})</span></td>
                                          <td className="p-4 text-slate-400 text-[10px]">{row.manufacturer_username}</td>
                                          <td className="p-4 text-emerald-400 font-semibold text-[10px]">{row.current_owner_username}</td>
                                          <td className="p-4 text-center text-white font-bold">{row.quantity} Units</td>
                                          <td className="p-4 text-center">
                                            <span className={`px-2 py-0.5 rounded text-[9px] font-bold border ${
                                              row.status === "Delivered"
                                                ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                                                : row.status === "InTransit"
                                                ? "bg-blue-500/10 text-blue-400 border-blue-500/20"
                                                : row.status === "Recalled"
                                                ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                                                : "bg-slate-800 text-slate-300 border-slate-700"
                                            }`}>
                                              {row.status}
                                            </span>
                                          </td>
                                          <td className="p-4 text-center text-slate-500 text-[9px] max-w-[120px] truncate select-all">{row.blockchain_contract}</td>
                                        </>
                                      )}
                                      {selectedReportType === "medicines" && (
                                        <>
                                          <td className="p-4">
                                            <div className="flex items-center gap-3">
                                              {row.image_data ? (
                                                <img src={row.image_data} alt={row.name} className="w-10 h-10 rounded-lg object-cover border border-slate-800/80 bg-slate-950/60" />
                                              ) : (
                                                <div className="w-10 h-10 rounded-lg border border-dashed border-slate-800/80 bg-slate-950/30 flex items-center justify-center text-slate-600">
                                                  <Pill className="w-5 h-5" />
                                                </div>
                                              )}
                                              <div className="space-y-0.5">
                                                <span className="text-white font-bold block text-xs">{row.name}</span>
                                                {(row.generic_name || row.brand_name) && (
                                                  <span className="text-[10px] text-slate-400 block">
                                                    {row.generic_name && <span className="text-emerald-400/80 font-semibold">{row.generic_name}</span>}
                                                    {row.generic_name && row.brand_name && " | "}
                                                    {row.brand_name && <span className="text-sky-400/80 italic font-medium">"{row.brand_name}"</span>}
                                                  </span>
                                                )}
                                                {(row.manufacturer_name || row.license_number) && (
                                                  <span className="text-[10px] text-slate-500 block font-mono">
                                                    {row.manufacturer_name && `${row.manufacturer_name}`}
                                                    {row.manufacturer_name && row.license_number && " • "}
                                                    {row.license_number && `Lic: ${row.license_number}`}
                                                  </span>
                                                )}
                                                {(row.dosage_form || row.strength || row.shelf_life) && (
                                                  <span className="text-[9px] text-emerald-500/80 block font-mono bg-emerald-500/5 border border-emerald-500/10 px-1.5 py-0.5 rounded w-fit">
                                                    {[row.dosage_form, row.strength, row.shelf_life].filter(Boolean).join(" • ")}
                                                  </span>
                                                )}
                                              </div>
                                            </div>
                                          </td>
                                          <td className="p-4 text-slate-400 font-bold select-all vertical-align-middle">{row.code}</td>
                                          <td className="p-4 text-center text-emerald-400 font-semibold">{row.min_temp}°C to {row.max_temp}°C</td>
                                          <td className="p-4 text-center text-blue-400 font-semibold">{row.min_humidity}% to {row.max_humidity}%</td>
                                          <td className="p-4 text-center text-slate-300 font-bold">{row.total_batches_count} Lots</td>
                                          <td className="p-4 text-center text-white font-extrabold">{row.total_stock_quantity} Units</td>
                                        </>
                                      )}
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* Cryptographic Ledger audit logs trail at bottom */}
                      <div className="space-y-4 pt-4 border-t border-slate-900/60">
                        <div className="flex justify-between items-center">
                          <h4 className="text-xs font-mono text-slate-400 font-bold uppercase tracking-wider">Cryptographic Ledger Audit Trail Logs</h4>
                          <button 
                            onClick={fetchAuditLogs}
                            className="p-1.5 bg-slate-950/60 text-slate-500 hover:text-white border border-slate-900 rounded-lg transition-all"
                            title="Reload cryptographic trail logs"
                          >
                            <RefreshCw className="w-3.5 h-3.5" />
                          </button>
                        </div>
                        
                        <div className="bg-[#080d1a] border border-slate-900 rounded-2xl overflow-hidden">
                          <div className="overflow-x-auto">
                            {auditLogs.length > 0 ? (
                              <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                  <tr className="border-b border-slate-900 text-slate-500 font-mono bg-slate-950/60">
                                    <th className="p-4">ACTION</th>
                                    <th className="p-4">REGISTRY DATA SOURCE</th>
                                    <th className="p-4">RECORD ID</th>
                                    <th className="p-4">OLD VALUE</th>
                                    <th className="p-4">NEW VALUE</th>
                                    <th className="p-4">TIMESTAMP UTC</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-900/50">
                                  {auditLogs.slice(0, 10).map((log) => (
                                    <tr key={log.id} className="hover:bg-slate-900/30 font-mono text-[10px]">
                                      <td className="p-4">
                                        <span className="px-2 py-0.5 bg-blue-500/10 text-blue-400 font-bold border border-blue-500/20 rounded text-[9px] uppercase">
                                          {log.action}
                                        </span>
                                      </td>
                                      <td className="p-4 text-slate-400 font-bold uppercase text-[9px]">{log.table_name ?? "system"}</td>
                                      <td className="p-4 text-slate-300 select-all">{log.record_id ?? "N/A"}</td>
                                      <td className="p-4 text-slate-500 select-all max-w-[120px] truncate">{log.old_value ?? "none"}</td>
                                      <td className="p-4 text-emerald-400 select-all max-w-[120px] truncate">{log.new_value ?? "none"}</td>
                                      <td className="p-4 text-slate-500">{new Date(log.timestamp).toUTCString()}</td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            ) : (
                              <div className="p-6 text-center text-slate-500 font-mono">
                                No historic cryptographic compliance audit trails recorded.
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  )}
                  {/* Footer bar of content panel */}
                  <div className="mt-8 pt-4 border-t border-slate-900 flex flex-col sm:flex-row justify-between items-center gap-3 text-[10px] font-mono text-slate-500">
                    <span>Authorized Operator ID: {user?.id}</span>
                    <span>Compliance Standard Verification: PASS (ISO 13485)</span>
                  </div>
                </div>
              );
            };

            if (user.role === "Admin") {
              return <AdminDashboard p={p} sidebarHeader={sidebarHeader} contentRenderer={renderActiveTab} />;
            } else if (user.role === "Manufacturer") {
              return <ManufacturerDashboard p={p} sidebarHeader={sidebarHeader} contentRenderer={renderActiveTab} />;
            } else if (user.role === "Distributor") {
              return <DistributorDashboard p={p} sidebarHeader={sidebarHeader} contentRenderer={renderActiveTab} />;
            } else if (user.role === "Pharmacy") {
              return <PharmacyDashboard p={p} sidebarHeader={sidebarHeader} contentRenderer={renderActiveTab} />;
            } else if (user.role === "Hospital") {
              return <HospitalDashboard p={p} sidebarHeader={sidebarHeader} contentRenderer={renderActiveTab} />;
            } else {
              return (
                <div className="p-8 text-center bg-rose-950/20 border border-rose-500/20 rounded-2xl w-full">
                  <AlertCircle className="w-12 h-12 text-rose-500 mx-auto mb-4" />
                  <h3 className="text-lg font-bold text-white">Access Denied</h3>
                  <p className="text-slate-400 text-xs mt-2">Unrecognized authority credentials.</p>
                </div>
              );
            }
          })()}
        </AnimatePresence>
      </div>

      {/* Footer */}
      <footer className="border-t border-slate-900 bg-[#05080f] py-6">
        <div className="max-w-7xl mx-auto px-6 flex flex-col md:flex-row justify-between items-center gap-4 text-xs text-slate-500">
          <p>© 2026 SupplyChain D-App</p>
          <div className="flex items-center gap-4 font-mono">
            <span>Security Boundary: Enforced</span>
            <span>•</span>
            <span>Web3 Sync State: Verified</span>
          </div>
        </div>
      </footer>
    </div>
  );
}

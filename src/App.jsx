import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { ProtectedRoute } from "./components/ui";
import About from "./pages/About";
import Account from "./pages/Account";
import DonateForm from "./pages/DonateForm";
import Home from "./pages/Home";
import { ForgotPassword, Login, Register, ResetPassword, VerifyEmail } from "./pages/AuthPages";
import NotFound from "./pages/NotFound";
import RequestForm from "./pages/RequestForm";
import WhyDonate from "./pages/WhyDonate";
import StaffDashboard from "./pages/staff/StaffDashboard";
import ManageDonors from "./pages/staff/ManageDonors";
import ManageRequests from "./pages/staff/ManageRequests";
import ManageStock from "./pages/staff/ManageStock";

const user = (el) => <ProtectedRoute>{el}</ProtectedRoute>;
const staff = (el) => <ProtectedRoute staff>{el}</ProtectedRoute>;

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="about" element={<About />} />
        <Route path="why-donate" element={<WhyDonate />} />

        <Route path="login" element={<Login />} />
        <Route path="register" element={<Register />} />
        <Route path="forgot-password" element={<ForgotPassword />} />
        <Route path="reset-password/:uid/:token" element={<ResetPassword />} />
        <Route path="verify-email/:token" element={<VerifyEmail />} />

        <Route path="account" element={user(<Account />)} />
        <Route path="donate" element={user(<DonateForm />)} />
        <Route path="request" element={user(<RequestForm />)} />

        <Route path="staff" element={staff(<StaffDashboard />)} />
        <Route path="staff/requests" element={staff(<ManageRequests />)} />
        <Route path="staff/stock" element={staff(<ManageStock />)} />
        <Route path="staff/donors" element={staff(<ManageDonors />)} />

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}

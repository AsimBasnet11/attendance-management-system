import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { RequireAuth, RequirePerm } from './components/ProtectedRoute'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Attendance from './pages/Attendance'
import Corrections from './pages/Corrections'
import Leave from './pages/Leave'
import WorkLogs from './pages/WorkLogs'
import Projects from './pages/Projects'
import ProjectDetail from './pages/ProjectDetail'
import Users from './pages/Users'
import Roles from './pages/Roles'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<Dashboard />} />
        <Route
          path="attendance"
          element={
            <RequirePerm any={['attendance.view_attendance', 'attendance.view_all_attendance']}>
              <Attendance />
            </RequirePerm>
          }
        />
        <Route
          path="corrections"
          element={
            <RequirePerm any={['attendance.add_attendancecorrection', 'attendance.review_correction']}>
              <Corrections />
            </RequirePerm>
          }
        />
        <Route path="leave" element={<RequirePerm perm="leaves.view_leaverequest"><Leave /></RequirePerm>} />
        <Route path="worklogs" element={<RequirePerm perm="worklogs.view_worklog"><WorkLogs /></RequirePerm>} />
        <Route path="projects" element={<RequirePerm perm="projects.view_project"><Projects /></RequirePerm>} />
        <Route path="projects/:id" element={<RequirePerm perm="projects.view_project"><ProjectDetail /></RequirePerm>} />
        <Route path="users" element={<RequirePerm any={['accounts.view_user', 'accounts.add_user']}><Users /></RequirePerm>} />
        <Route path="roles" element={<RequirePerm perm="accounts.manage_roles"><Roles /></RequirePerm>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

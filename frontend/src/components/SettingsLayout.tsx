import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { Icon } from "./icons";

/** The administration area: Organization, Account security and the staff console, with a sidebar of their own. */
export default function SettingsLayout() {
  const { user } = useAuth();
  const individual = user?.org?.plan === "individual";
  return (
    <div className="admin-area">
      <aside className="admin-side" aria-label="Administration">
        <div className="admin-group">
          <div className="admin-label">Account</div>
          <NavLink to="/settings/organization"><Icon name="users" size={18} />{individual ? "Account" : "Organization"}</NavLink>
          <NavLink to="/settings/security"><Icon name="key" size={18} />Account security</NavLink>
        </div>
        {user?.platform_admin && <div className="admin-group">
          <div className="admin-label">GeoEstate</div>
          <NavLink to="/admin"><Icon name="globe" size={18} />Staff console</NavLink>
        </div>}
        <div className="admin-group admin-back"><NavLink to="/" end><Icon name="navHub" size={18} />Back to Geohub</NavLink></div>
      </aside>
      <div className="admin-body"><Outlet /></div>
    </div>
  );
}

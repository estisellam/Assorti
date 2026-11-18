import type { User } from "../../types/auth";
import { formatShortDate } from "../../utils/format";
import styles from "./AccountInformation.module.css";

interface AccountInformationProps {
  user: User;
}

export function AccountInformation({ user }: AccountInformationProps) {
  return (
    <dl className={styles.list}>
      <div>
        <dt>Account ID</dt>
        <dd>{user.id}</dd>
      </div>
      <div>
        <dt>Email</dt>
        <dd>{user.email}</dd>
      </div>
      <div>
        <dt>Joined</dt>
        <dd>{formatShortDate(user.created_at)}</dd>
      </div>
      <div>
        <dt>Last Updated</dt>
        <dd>{user.updated_at ? formatShortDate(user.updated_at) : "Not updated yet"}</dd>
      </div>
    </dl>
  );
}

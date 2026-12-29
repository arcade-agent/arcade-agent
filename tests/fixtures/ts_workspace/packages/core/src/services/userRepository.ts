import { User } from "../models";

export interface UserRepository {
  find(id: string): User | undefined;
  save(user: User): void;
}

export class InMemoryUserRepository implements UserRepository {
  private readonly users = new Map<string, User>();

  find(id: string): User | undefined {
    return this.users.get(id);
  }

  save(user: User): void {
    this.users.set(user.id, user);
  }
}

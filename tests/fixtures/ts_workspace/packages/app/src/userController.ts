import { User } from "@core/models";
import { InMemoryUserRepository, UserRepository } from "@core/services";

export class UserController {
  constructor(private readonly repository: UserRepository = new InMemoryUserRepository()) {}

  register(id: string, name: string): User {
    const user = new User(id, name);
    this.repository.save(user);
    return user;
  }
}

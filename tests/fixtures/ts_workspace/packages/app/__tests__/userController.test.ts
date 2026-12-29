import { UserController } from "../src";

export class UserControllerSpec {
  run(): string {
    return new UserController().register("1", "Ada").name;
  }
}

package main

import (
	"example.com/go_project/internal/service"
	"example.com/go_project/pkg/model"
)

// Run wires the service and registers an initial user.
func Run() *model.User {
	store := &service.InMemoryStore{}
	svc := service.NewUserService(store)
	return svc.Register(1, "alice")
}

func main() {
	_ = Run()
}

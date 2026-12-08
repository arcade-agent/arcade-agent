package service

import "example.com/go_project/pkg/model"

// UserStore defines persistence operations for users.
type UserStore interface {
	Get(id int) *model.User
	Save(user *model.User) error
}

// InMemoryStore implements UserStore in memory.
type InMemoryStore struct {
	users map[int]*model.User
}

// Get fetches a user by ID.
func (s *InMemoryStore) Get(id int) *model.User {
	return s.users[id]
}

// Save stores a user in memory.
func (s *InMemoryStore) Save(user *model.User) error {
	s.users[user.ID] = user
	return nil
}

// UserService coordinates user registration workflows.
type UserService struct {
	store UserStore
}

// NewUserService constructs a UserService backed by store.
func NewUserService(store UserStore) *UserService {
	return &UserService{store: store}
}

// Register creates and persists a new user.
func (svc *UserService) Register(id int, name string) *model.User {
	user := model.NewUser(id, name)
	_ = svc.store.Save(user)
	return user
}

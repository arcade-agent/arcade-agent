package model

// AuditMeta provides embedded metadata fields promoted to domain structs.
type AuditMeta struct {
	CreatedBy string
}

// Identifiable marks types that expose a display label.
type Identifiable interface {
	DisplayName() string
}

// User represents a domain user with an embedded AuditMeta struct.
type User struct {
	AuditMeta
	ID   int
	Name string
}

// NewUser constructs a User pointer.
func NewUser(id int, name string) *User {
	return &User{
		AuditMeta: AuditMeta{CreatedBy: "system"},
		ID:        id,
		Name:      name,
	}
}

// DisplayName uses a value receiver and satisfies Identifiable.
func (u User) DisplayName() string {
	return u.Name
}

// Rename uses a pointer receiver on the same struct.
func (u *User) Rename(name string) {
	u.Name = name
}

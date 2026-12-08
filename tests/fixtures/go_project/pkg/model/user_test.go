package model

import "testing"

type TestUserFixture struct {
	Label string
}

func helperForUserTests() string {
	return "fixture"
}

func TestUserRename(t *testing.T) {
	u := NewUser(1, helperForUserTests())
	u.Rename("updated")
	if u.DisplayName() != "updated" {
		t.Fatalf("unexpected name: %s", u.DisplayName())
	}
}

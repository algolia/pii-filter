package pii

import (
	"reflect"
	"testing"
)

// Mirrors tests/test_phone_validation.py: PHONE validates international numbers
// with libphonenumber (ITU-T E.164) and matches Python on the golden corpus.

var phoneValidGrouped = []string{
	"+1 202 555 0187",
	"+33 1 99 00 42 68",
	"+44 20 7946 0958",
	"+49 30 23125 042",
}

var phoneValidCompact = []string{
	"+12025550187",
	"+33199004268",
	"+442079460958",
	"+493023125042",
}

var phoneValid00Grouped = []string{
	"001 202 555 0187",
	"0033 1 99 00 42 68",
	"0044 20 7946 0958",
	"0049 30 23125 042",
}

var phoneValid00Compact = []string{
	"0033199004268",
	"00442079460958",
	"00493023125042",
}

var phoneRegionlessNational = []string{
	"05.36.49.56.78",
	"01 99 00 12 34",
	"000 766 196",
}

func phoneAllValid() []string {
	var all []string
	all = append(all, phoneValidGrouped...)
	all = append(all, phoneValidCompact...)
	all = append(all, phoneValid00Grouped...)
	all = append(all, phoneValid00Compact...)
	return all
}

func phoneInvalidCases() []string {
	return []string{
		"+1 111 111 1111",
		"+1 2345678901234",
		"+999 1234 5678",
		"+33 1 99 00 42 68999",
		"+1234567",
		"+1234567890123456",
		"192.168.1.1",
		"192.168.1.300",
		"2506.12345",
		"2026-06-29",
		"123456",
		"1234567890123456",
	}
}

func phoneTexts(text string) []string {
	var out []string
	for _, f := range DefaultAnalyzer().Analyze(text) {
		if f.Entity == EntityPhone {
			out = append(out, f.Text)
		}
	}
	return out
}

func TestPhoneE164ValidatesInternationalNumbers(t *testing.T) {
	for _, number := range phoneAllValid() {
		if !PhoneE164(number) {
			t.Errorf("PhoneE164(%q) = false, want true", number)
		}
		if !PhoneValid(number) {
			t.Errorf("PhoneValid(%q) = false, want true", number)
		}
	}
}

func TestPhoneE164RejectsImpossibleAndLookalikes(t *testing.T) {
	for _, number := range phoneInvalidCases() {
		if PhoneE164(number) {
			t.Errorf("PhoneE164(%q) = true, want false", number)
		}
		if PhoneValid(number) {
			t.Errorf("PhoneValid(%q) = true, want false", number)
		}
	}
}

func TestPhoneE164RejectsBareNationalNumbers(t *testing.T) {
	for _, number := range phoneRegionlessNational {
		if PhoneE164(number) {
			t.Errorf("PhoneE164(%q) = true, want false (no country code)", number)
		}
	}
}

func TestPhoneValidKeepsRegionlessFallback(t *testing.T) {
	for _, number := range phoneRegionlessNational {
		if !PhoneValid(number) {
			t.Errorf("PhoneValid(%q) = false, want true (regionless fallback)", number)
		}
	}
	if got, want := phoneTexts("fr line 05.36.49.56.78 ok"), []string{"05.36.49.56.78"}; !reflect.DeepEqual(got, want) {
		t.Errorf("got %v, want %v", got, want)
	}
}

func TestPhoneDetectorValidatesInternationalForms(t *testing.T) {
	for _, number := range phoneAllValid() {
		text := "Call " + number + " now."
		if got, want := phoneTexts(text), []string{number}; !reflect.DeepEqual(got, want) {
			t.Errorf("phone detector on %q: got %v, want %v", text, got, want)
		}
	}
}

func TestPhoneDetectorRejectsImpossibleAndLookalikes(t *testing.T) {
	texts := []string{
		"Call +1 111 111 1111 now.",
		"Ref +1 2345678901234 today.",
		"Bogus +999 1234 5678.",
		"Too long +33 1 99 00 42 68999.",
		"Short +1234567 this week.",
		"Huge +1234567890123456 bytes.",
		"See arXiv:2506.12345 for the benchmark.",
		"Tried 192.168.1.300 but it failed.",
		"IP 192.168.1.1 is an address.",
		"The build finished at 2026-06-29 in CI.",
		"Only 42 seats remain in room 204.",
	}
	for _, text := range texts {
		if got := phoneTexts(text); len(got) != 0 {
			t.Errorf("phone detector on %q: got %v, want none", text, got)
		}
	}
}
